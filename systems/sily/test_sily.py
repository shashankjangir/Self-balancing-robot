"""Checks SILy's rough model. These prove that the sums are right, not the guesses."""

import sys
from pathlib import Path

import mujoco
import numpy as np
import pytest

sys.path.append(str(Path(__file__).parent))
from sily import BODY, LEVELS, WHEEL, Params, Sily, add_up, largest_lean, steepest_slope  # noqa: E402


def test_mujoco_weighs_what_the_table_says():
    total = 2 * WHEEL.middle + sum(g.middle for g in BODY)
    assert Sily().load().body_mass.sum() == pytest.approx(total, abs=0.01)
    assert all(g.low <= g.middle <= g.high for g in (WHEEL, *BODY))


def test_equations_match_mujoco():
    sily = Sily()
    model = sily.load()
    data = mujoco.MjData(model)
    state, volts = np.array([0, 0.1, 0, 0.3, 0.2, 0.1]), np.array([4.0, 1.0])
    sily.write(model, data, state)
    sily.apply(data, volts)
    for _ in range(20):
        mujoco.mj_step(model, data)
        state = sily.step(state, volts, 0.001)
    np.testing.assert_allclose(sily.read(model, data), state, atol=0.005)


@pytest.mark.parametrize("level", LEVELS.values())
def test_one_controller_balances_every_guess(level):
    assert largest_lean(Sily(Params(**add_up(level)))) >= 15


@pytest.mark.parametrize("lean", [15, 30, 60])
def test_the_steepest_slope_is_where_mujoco_stands_still(lean):
    sily = Sily()
    p = sily.params
    slope = np.radians(steepest_slope(p, lean))
    model = sily.load()
    model.opt.gravity[:] = -9.81 * np.sin(slope), 0, -9.81 * np.cos(slope)  # uphill is forwards
    data = mujoco.MjData(model)
    volts = p.total_mass * 9.81 * np.sin(slope) * p.radius / 2 / p.torque_per_volt
    sily.write(model, data, [0, slope + np.radians(lean), 0, 0, 0, 0])
    sily.apply(data, [volts, 0])
    for _ in range(50):
        mujoco.mj_step(model, data)
    after = sily.read(model, data)
    assert abs(after[3]) < 0.02 and abs(after[4]) < 0.05  # neither rolls nor tips
