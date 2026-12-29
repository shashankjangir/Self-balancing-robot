"""Checks the ballbot's model, its targets, its plans and its dashboard view."""

import sys
from pathlib import Path

import mujoco
import numpy as np
import pytest

import lessons_ballbot as lessons
from ballbot import MOVES, RESULTS, WHEEL_ANGLE, WHEEL_LIMIT, WHEEL_RADIUS, WHEEL_TURNS, Ballbot
from ballbot import follow, leaning, planning, tilt, wheel_torques
from control import KalmanFilter, Mpc
from learning import Trainer

sys.path.append(str(Path(__file__).parents[2] / "dashboard"))


@pytest.fixture(scope="module")
def plant():
    return Ballbot()


def test_write_and_read_agree(plant):
    model = plant.load()
    data = mujoco.MjData(model)
    states = np.random.default_rng(0).uniform(-1, 1, (50, 8))
    for state in states:
        plant.write(model, data, state)
        np.testing.assert_allclose(plant.read(model, data), state, atol=1e-9)
        mujoco.mj_forward(model, data)
        spin = np.zeros(6)
        mujoco.mj_objectVelocity(model, data, mujoco.mjtObj.mjOBJ_BODY, model.body("ball").id, spin, 0)
        np.testing.assert_allclose(spin[:2] * 0.11, [-state[5], state[4]], atol=1e-9)


@pytest.mark.parametrize("axis", [0, 1])
def test_equations_match_mujoco_in_a_plane(plant, axis):
    rng = np.random.default_rng(axis)
    for _ in range(20):
        start, torque = np.zeros(8), np.zeros(2)
        start[axis::2] = rng.uniform(-1, 1, 4) * [1, np.radians(30), 1, 2]
        torque[axis] = rng.uniform(-3, 3)
        gap = lessons.gap_to_equations(plant, start, torque, 0.1)
        # The simulated floor and grip give a little, so the match is close and not perfect.
        assert np.all(gap < [0.001, 0.001, 0.001, 0.001, 0.01, 0.01, 0.02, 0.02])


def test_leaning_diagonally_nearly_splits_into_two_planes(plant):
    assert lessons.gap_to_equations(plant, leaning(5, 45), np.zeros(2), 0.1).max() < 0.005


def test_torque_directions_do_not_depend_on_where_it_faces(plant):
    model = plant.load()
    for yaw in (0, 1, 2.5):
        data = mujoco.MjData(model)
        plant.write(model, data, np.zeros(8))
        data.qpos[3:7] = np.cos(yaw / 2), 0, 0, np.sin(yaw / 2)
        for _ in range(100):
            plant.apply(data, [1.0, 0.0])
            mujoco.mj_step(model, data)
        state = plant.read(model, data)
        assert state[4] > 0.1 and state[2] < -0.01
        assert abs(state[5]) < 1e-3 and abs(state[3]) < 1e-3
        np.testing.assert_allclose(plant.torques(data), [1, 0], atol=0.01)


def test_wheel_torques_add_up(plant):
    wanted = np.array([1.0, -2.0, 0.3])
    total = np.zeros(3)
    for turn, torque in zip(WHEEL_TURNS, wheel_torques(wanted)):
        up, side = np.cos(WHEEL_ANGLE), np.sin(WHEEL_ANGLE)
        touch = plant.params.ball_radius * np.array([side * np.cos(turn), side * np.sin(turn), up])
        total += np.cross(touch, torque / WHEEL_RADIUS * np.array([-np.sin(turn), np.cos(turn), 0]))
    np.testing.assert_allclose(total, wanted, atol=1e-12)
    corners = [wheel_torques([a, b, 0]) for a in (-3, 3) for b in (-3, 3)]
    assert np.abs(corners).max() < WHEEL_LIMIT


@pytest.mark.parametrize("name", ["PID", "LQR", "MPC"])
def test_meets_the_targets(plant, name):
    controller = lessons.controllers(plant)[name]
    for direction in (0, 30, 135):
        assert lessons.recovery(plant, controller, direction) < 3
    assert lessons.furthest(plant, controller, 30) < 0.1


def test_filter_is_needed_with_noisy_sensors(plant):
    without = lessons.controllers(plant)["LQR"]
    with_filter = lessons.controllers(plant, KalmanFilter)["LQR"]
    assert lessons.recovery(plant, without, 0, noise=1) == np.inf
    assert lessons.recovery(plant, with_filter, 0, noise=1) < 3


@pytest.mark.parametrize("name", MOVES)
def test_plans_obey_the_equations_and_arrive(plant, name):
    times, states, inputs = planning.load(RESULTS / f"{name}_plan.csv", plant)
    assert np.abs(planning.gaps(plant, states, inputs, times[1])).max() < 1e-3
    assert np.abs(inputs).max() <= 2.001
    assert np.linalg.norm(states[:2, -1]) == pytest.approx(1, abs=1e-3)
    assert lessons.move(plant, follow(plant, name), states[:, -1], saved=True)[0] < 3


def test_known_misses(plant):
    """A sudden 1 m target topples LQR, and a speed limit with a short look-ahead traps MPC."""
    assert lessons.move(plant, lessons.Lqr(plant), lessons.ALONG)[0] == np.inf
    trapped = Mpc(plant, {**plant.state_limits, 4: 0.8, 5: 0.8})
    arrived, _, states, _ = lessons.move(plant, trapped, lessons.ALONG)
    assert arrived == np.inf and states[-1, 0] > 3


def test_circle_is_a_motion_of_the_linear_model(plant):
    a, b = plant.linearise()
    state = plant.circle(0.7, 0.3, 6)
    change = (plant.circle(0.7 + 1e-5, 0.3, 6) - plant.circle(0.7 - 1e-5, 0.3, 6)) / 2e-5
    torque, *_ = np.linalg.lstsq(b, change - a @ state, rcond=None)
    np.testing.assert_allclose(a @ state + b @ torque, change, atol=1e-6)


def test_training_can_start(plant):
    trainer = Trainer(plant, "balance")
    assert 0 < trainer.round() < 1
    assert all(np.isfinite(w).all() for w in trainer.actor.weights)


def test_dashboard_view():
    from view_ballbot import View

    view = View()
    names = [c.id for c in view.controllers if not c.id.startswith("learned")]
    assert names[:2] == ["pid", "planned"]
    rng = np.random.default_rng(0)
    for name in names:
        view.set_state({c.id: c.default for c in view.start})
        view.data.time = 0
        controller = view.make_controller(name)
        states = []
        for step in range(4000):
            if step % 4 == 0:
                view.apply(view.control(controller, rng))
            mujoco.mj_step(view.model, view.data)
            states.append(view.plant.read(view.model, view.data))
        assert set(view.read()) == {r.id for r in view.readings}
        assert np.degrees(tilt(np.array(states)))[-500:].max() < 1, name
        for setting in next(c for c in view.controllers if c.id == name).settings:
            view.change_setting(controller, setting.id, setting.default)
    view.set_param("com_height", 0.5)
    view.data.qpos[2] = 0.4
    view.after_pose()
    assert view.data.qpos[2] == pytest.approx(0.11)
    view.goal_values.update(period=8, x=0.5)
    assert view.goal(0, view.goal_values)[0] == pytest.approx(0.9)
