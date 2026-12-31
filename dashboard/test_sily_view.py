"""SILy's rough model on the dashboard."""

import numpy as np
import pytest

from systems import SYSTEMS, Session
from test_steering import drive, started

VIEW = SYSTEMS["sily"][1]


@pytest.mark.parametrize("controller", ["lqr", "mpc"])
@pytest.mark.parametrize("preset", VIEW.presets, ids=lambda p: p.name)
def test_every_weight_guess_can_be_driven(preset, controller):
    session = started("sily", controller, preset.values)
    drive(session, 1)
    moved, lean = drive(session, 4, forward=1)
    assert moved[0] > (1 if controller == "lqr" else 0.7)  # MPC is not told of the speed
    stopped, lean_after = drive(session, 5)
    assert abs(stopped[3]) < 0.1
    assert max(lean, lean_after) < 25  # its weight sits low, so it has to lean far to speed up


def test_it_turns_right():
    turned, _ = drive(started("sily"), 1.5, right=1)
    assert -np.pi < turned[2] < -0.5


def test_the_page_is_told_that_it_is_guessed():
    scene = Session("sily").describe()
    assert scene["guesses"] and not scene["tasks"] and not scene["canNavigate"]
    middle = next(p for p in scene["presets"] if p["name"] == "Middle guess")
    defaults = {c["id"]: c["default"] for c in scene["params"]}
    assert all(defaults[name] == value for name, value in middle["values"].items())
    assert not Session("cart-pendulum").describe()["guesses"]
