"""The equations agree with MuJoCo, the targets are met or missed as the notes say, and the plan works."""

import sys
from dataclasses import replace
from pathlib import Path

import mujoco
import numpy as np
import pytest

import double_pendulum as dp
from control import Controller, KalmanFilter, Lqr, Mpc
from learning import Trainer
from plant import settled_after, simulate

ONE = np.radians(1)
PLANT = dp.DoublePendulum()


def run(law, start, seconds, filtered=False, **options):
    estimator = KalmanFilter(PLANT) if filtered else None
    times, states, _ = simulate(PLANT, Controller(PLANT, law, estimator), start, seconds, **options)
    states = PLANT.wrap(states.T).T
    return settled_after(times, states, {1: ONE, 2: ONE}), np.abs(states).max(axis=0)


def leaning(lower, upper):
    return np.array([0, lower * ONE, upper * ONE, 0, 0, 0])


@pytest.mark.parametrize(
    "changes", [{}, {"mass2": 0.4, "length1": 0.7, "length2": 0.25, "hinge_damping": 0.02, "gravity": 3.0}]
)
def test_equations_agree_with_mujoco(changes):
    plant = dp.DoublePendulum(replace(dp.Params(), **changes))
    model = plant.load()
    data = mujoco.MjData(model)
    rng = np.random.default_rng(0)
    states = rng.uniform(-1, 1, (300, 6)) * [1.4, np.pi, np.pi, 3, 15, 15]
    forces = rng.uniform(-20, 20, (1, 300))
    mine = plant.derivatives(states.T, forces).T
    for state, force, slope in zip(states, forces[0], mine):
        plant.write(model, data, state)
        np.testing.assert_allclose(plant.read(model, data), state, atol=1e-12)
        data.ctrl[0] = force
        mujoco.mj_forward(model, data)
        real = [data.qacc[0], data.qacc[1], data.qacc[1] + data.qacc[2]]
        np.testing.assert_allclose(slope, [*state[3:], *real], rtol=1e-8, atol=1e-8)


def test_energy_stays_the_same_without_friction():
    plant = dp.DoublePendulum(replace(dp.Params(), cart_damping=0, hinge_damping=0))
    model = plant.load()
    model.opt.timestep = 0.0005  # the small drift is the integrator's: it shrinks 8 times per halving
    model.opt.enableflags |= mujoco.mjtEnableBit.mjENBL_ENERGY
    data = mujoco.MjData(model)
    plant.write(model, data, leaning(20, -10))
    energies = []
    for _ in range(4000):
        mujoco.mj_step(model, data)
        energies.append(data.energy.sum())
    assert np.ptp(energies) < 1e-4


LAWS = {
    "bend": lambda: dp.Pid(PLANT, dp.GAINS["bend"]),
    "lqr": lambda: Lqr(PLANT),
    "mpc": lambda: Mpc(PLANT),
}


@pytest.mark.parametrize("name", LAWS)
def test_balancing_targets(name):
    for start in (leaning(3, 3), leaning(3, -3)):
        settled, furthest = run(LAWS[name](), start, 6)
        assert settled <= 5 and furthest[0] < dp.RAIL
    _, furthest = run(LAWS[name](), leaning(0.5, 0.5), 30)
    assert furthest[1:3].max() <= ONE


def test_pid_on_the_upper_rod_misses_one_target():
    law = dp.Pid(PLANT, dp.GAINS["upper"])
    assert max(run(law, start, 6)[0] for start in (leaning(3, 3), leaning(3, -3))) <= 5
    assert ONE < run(law, leaning(0.5, 0.5), 5)[1][1:3].max() < 1.5 * ONE


def test_pid_on_the_lower_rod_falls():
    settled, furthest = run(dp.Pid(PLANT, dp.GAINS["lower"]), leaning(0.5, 0.5), 5)
    assert settled == np.inf and furthest[1] > np.pi / 2


def test_noise_needs_the_filter():
    assert run(Lqr(PLANT), leaning(3, 3), 7, noise=1)[0] > 5
    assert run(Lqr(PLANT), leaning(3, 3), 7, True, noise=1)[0] < 5


def test_plan_obeys_the_equations_and_its_limits():
    times, states, inputs = dp.planning.load(dp.PLAN_PATH, PLANT)
    assert np.abs(dp.planning.gaps(PLANT, states, inputs, times[1])).max() < 2e-3
    np.testing.assert_allclose(states[:, 0], dp.HANGING, atol=1e-5)
    np.testing.assert_allclose(PLANT.wrap(states[:, -1]), 0, atol=1e-5)
    assert np.abs(inputs).max() <= 14.001 and np.abs(states[0]).max() <= 1.001


def test_swing_up_target():
    law = dp.swing_up(PLANT)
    settled, furthest = run(law, dp.HANGING, 16)
    assert settled <= 15 and furthest[0] < dp.RAIL
    assert run(law, dp.HANGING, 8, True, noise=1, seed=1)[1][0] < dp.RAIL
    law.feedback = False
    assert run(law, dp.HANGING, 7)[0] == np.inf


def test_calms_wild_spinning_and_then_swings_up():
    assert run(dp.swing_up(PLANT), np.array([0.5, 2, -1, 1, 9, -8]), 18)[0] < 17


@pytest.mark.parametrize("task", PLANT.tasks)
def test_can_be_practised(task):
    trainer = Trainer(PLANT, task, copies=64)
    assert 0 < trainer.round() < 1
    assert all(np.isfinite(w).all() for w in trainer.actor.weights)


def test_dashboard_view():
    sys.path.append(str(Path(__file__).parents[2] / "dashboard"))
    from view_double_pendulum import View

    view = View()
    for described in view.controllers:
        if described.id.startswith("learned"):
            continue
        view.set_state({c.id: c.default for c in view.start})
        controller = view.make_controller(described.id)
        for setting in described.settings:
            assert setting.min <= setting.default <= setting.max
            view.change_setting(controller, setting.id, setting.default)
        controller.reset()
        for step in range(1000):
            if step % 4 == 0:
                view.apply(view.control(controller, np.random.default_rng(step)))
            mujoco.mj_step(view.model, view.data)
        found = view.read()
        assert np.isfinite(list(found.values())).all()
        if described.id in ("pid", "lqr", "mpc"):
            assert abs(found["angle1"]) < 3 and abs(found["angle2"]) < 3
    for control in view.params:
        view.set_param(control.id, control.max)
