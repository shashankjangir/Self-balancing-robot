"""Checks the ball and plate: its model, its controllers and its dashboard view."""

import sys
from pathlib import Path

import mujoco
import numpy as np
import pytest

import ball_and_plate as bp
import lessons_ball_and_plate as lessons
import planning
from control import Controller, Lqr, Mpc
from learning import Trainer
from plant import simulate

sys.path.append(str(Path(__file__).parents[2] / "dashboard"))
PLANT = bp.BallAndPlate()


def test_write_then_read_gives_the_same_state():
    model, rng = PLANT.load(), np.random.default_rng(0)
    data = mujoco.MjData(model)
    for state in rng.uniform(-0.2, 0.2, (20, 6)):
        PLANT.write(model, data, state)
        np.testing.assert_allclose(PLANT.read(model, data), state, atol=1e-12)


def test_equations_match_mujoco_from_random_states():
    """With the tilts held, so that only the ball moves."""
    rng = np.random.default_rng(1)
    for _ in range(10):
        start = rng.uniform(-1, 1, 6) * [0.05, 0.05, 0.2, 0.2, 0.1, 0.1]
        times, states, inputs = simulate(PLANT, lessons.Script(lambda t: start[2:4]), start, 0.2)
        ours = lessons.by_equations(start, inputs)
        np.testing.assert_allclose(states[:, :2], ours[:, :2], atol=0.001)
        np.testing.assert_allclose(states[-1, 4:], ours[-1, 4:], atol=0.007)


def test_servo_follows_its_lag():
    times, states, inputs = simulate(PLANT, lessons.Script(lambda t: np.radians([5, -5])), np.zeros(6), 0.3)
    ours = lessons.by_equations(np.zeros(6), inputs)
    assert np.degrees(np.abs(states - ours)[:, 2:4].max()) < 0.4


def test_offset_explains_the_kick():
    """A sudden tilt first throws the ball the wrong way, as the longer equation says."""
    _, states, _ = simulate(PLANT, lessons.Script(lambda t: np.radians([5, 0])), np.zeros(6), 0.3)
    assert states[:, 4].min() < -0.03
    np.testing.assert_allclose(states[:, 4], lessons.with_offset(states), atol=0.007)


@pytest.mark.parametrize("name, filtered", [("PID", False), ("LQR", False), ("MPC", False), ("LQR", True)])
def test_targets(name, filtered):
    noise = int(filtered)
    assert lessons.reach(lessons.controller(name, filtered), noise=noise)[0] <= lessons.SOON
    assert lessons.track(lessons.controller(name, filtered), noise=noise)[0] < lessons.TRACK_LIMIT


def test_mass_does_not_matter():
    light = bp.BallAndPlate(bp.Params(ball_mass=0.03))
    runs = [lessons.reach(lessons.controller("LQR"), world=world, duration=2)[2] for world in (PLANT, light)]
    assert np.abs(runs[0] - runs[1])[:, :2].max() < 0.004  # a heavy ball bends the servos a little


def test_a_quick_servo_shakes_without_the_filter():
    """A known weakness: the speed gain is above the limit of lesson 3."""
    quick = bp.BallAndPlate(bp.Params(servo_lag=0.02))
    *_, inputs = lessons.reach(lessons.controller("LQR"), world=quick)
    assert np.degrees(np.abs(inputs[-1000:]).max()) > 5
    assert lessons.reach(lessons.controller("LQR", True), world=quick, noise=1)[0] < 3


def test_plan_obeys_the_equations_and_arrives():
    times, states, inputs = planning.load(bp.PLAN, PLANT)
    assert np.abs(planning.gaps(PLANT, states, inputs, times[1])).max() < 1e-4
    assert np.degrees(np.abs(inputs).max()) < 9.01
    np.testing.assert_allclose(states[:, -1], [0.1, 0.1, 0, 0, 0, 0], atol=1e-4)
    arrived, past, *_ = lessons.cross(lessons.planned(), noise=1)
    assert arrived < 2 and past < 0.015


def test_mpc_keeps_the_ball_on_the_plate_where_lqr_loses_it():
    goal = bp.circle(0.1, 6, (0.06, 0))
    furthest = [
        np.abs(simulate(PLANT, lessons.controller(name, True), np.zeros(6), 8, goal=goal, noise=1)[1][:, :2]).max()
        for name in ("LQR", "MPC")
    ]
    assert furthest[0] > bp.EDGE > furthest[1]


def test_learning_runs():
    assert np.isfinite(Trainer(PLANT, "hold").round())


@pytest.fixture
def view():
    from view_ball_and_plate import View

    view = View()
    view.set_state({c.id: c.default for c in view.start})
    return view


def run(view, controller, seconds):
    rng = np.random.default_rng(0)
    for step in range(round(seconds / 0.001)):
        if step % 4 == 0:
            view.apply(view.control(controller, rng))
        mujoco.mj_step(view.model, view.data)


@pytest.mark.parametrize("name", ["pid", "planned", "lqr", "mpc"])
def test_view_controllers(view, name):
    view.noise["level"] = 1
    controller = view.make_controller(name)
    for setting in next(c for c in view.controllers if c.id == name).settings:
        view.change_setting(controller, setting.id, setting.default)
    run(view, controller, 4)
    end = 0.1 if name == "planned" else 0
    assert abs(view.read()["x"] - end) < 0.01 and abs(view.read()["y"] - end) < 0.01


def test_view_by_hand(view):
    controller = view.make_controller("lqr")
    view.set_param("ball_radius", 0.03)
    view.data.qpos[6:9] = 0.5, 0.05, 0.3  # dragged off the plate and dropped
    assert view.mode(controller) == "The ball is off the plate"
    assert not view.control(controller, np.random.default_rng(0)).any()
    view.after_pose()
    assert view.read()["x"] == pytest.approx(0.14)
    assert view.mode(controller) == ""
    run(view, controller, 3)
    assert abs(view.read()["x"]) < 0.01
    view.goal_values.update(radius=0.05, x=0.02)
    np.testing.assert_allclose(view.goal(0, view.goal_values)[:2], [0.07, 0])
