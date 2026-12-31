"""Driving the robots with a stick, and the ballbot on other balls."""

import numpy as np
import pytest

from systems import SYSTEMS, Session

ROBOTS = [("two-wheel-robot", name) for name in ("pid", "lqr", "mpc", "cpp")]
ROBOTS += [("ballbot", name) for name in ("pid", "lqr", "mpc")]


def started(system, controller="lqr", params=None):
    session = Session(system)
    for name, value in (params or {}).items():
        session.handle({"type": "param", "id": name, "value": value})
    session.handle({"type": "controller", "id": controller})
    session.handle({"type": "run", "running": True})
    return session


def drive(session, seconds, right=0.0, forward=0.0, news=True):
    """Hold the stick there and return the state afterwards and the largest lean, in degrees."""
    most = 0.0
    for _ in range(round(seconds * 25)):
        if news:
            session.handle({"type": "steer", "right": right, "forward": forward})
        session.advance(0.04)
        state = state_of(session)
        leans = state[2:4] if session.id == "ballbot" else state[1:2]
        most = max(most, np.degrees(np.linalg.norm(leans)))
    return state, most


def state_of(session):
    return session.system.true_plant.read(session.system.model, session.system.data)


@pytest.mark.parametrize(("system", "controller"), ROBOTS)
def test_forward_drives_and_letting_go_stops(system, controller):
    session = started(system, controller)
    drive(session, 1)
    along = 1 if system == "ballbot" else 0
    speed = 4 + along if system == "ballbot" else 3
    before = state_of(session)[along]
    moved, lean = drive(session, 3, forward=1)
    assert moved[along] - before > (1.0 if system == "ballbot" else 0.25)
    stopped, lean_after = drive(session, 3)
    assert abs(stopped[speed]) < 0.1
    assert max(lean, lean_after) < 15


def test_the_robot_turns_right_and_the_ballbot_rolls_right():
    turned, _ = drive(started("two-wheel-robot"), 1.5, right=1)
    assert -np.pi < turned[2] < -0.5  # left is positive
    rolled, _ = drive(started("ballbot"), 3, right=1)
    assert rolled[0] > 0.8
    assert abs(rolled[1]) < 0.1


def test_a_lost_signal_stops_the_robot():
    session = started("ballbot")
    drive(session, 2, forward=1)
    assert state_of(session)[5] > 0.3
    drive(session, 3, news=False)
    assert abs(state_of(session)[5]) < 0.1


def test_the_goal_waits_for_a_robot_that_is_held_back():
    session = started("two-wheel-robot", params={"grip": 0.05})  # wheels that slip
    state, _ = drive(session, 5, forward=1)
    assert session.system._gone[1] - state[0] <= 0.21
    session.handle({"type": "reset"})
    assert not session.system._gone.any()


@pytest.mark.parametrize("preset", SYSTEMS["ballbot"][1].presets, ids=lambda p: p.name)
def test_every_ball_can_be_driven(preset):
    session = started("ballbot", params=preset.values)
    assert session.system.data.qpos[2] == pytest.approx(preset.values["ball_radius"], abs=0.003)
    moved, lean = drive(session, 4, right=0.7, forward=0.7)
    assert lean < 15
    assert min(moved[:2]) > 0.7


def test_only_robots_can_be_steered_and_only_with_numbers():
    with pytest.raises(ValueError):
        Session("cart-pendulum").handle({"type": "steer", "right": 0, "forward": 1})
    session = Session("ballbot")
    for bad in ("1", None, float("nan"), True):
        with pytest.raises(ValueError):
            session.handle({"type": "steer", "right": bad, "forward": 0})
    session.handle({"type": "steer", "right": 5, "forward": 5})
    assert np.linalg.norm(session.system.stick) == pytest.approx(1)
