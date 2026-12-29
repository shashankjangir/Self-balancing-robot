"""Checks MPC against its targets, its limits, and LQR, which it should match away from them."""

import numpy as np
import pytest

import cart_pendulum as cp
from lqr import Lqr
from mpc import Limits, Mpc
from trials import simulate, target_rows


def test_meets_the_targets():
    assert all(passed for *_, passed in target_rows(Mpc()))


def test_plans_obey_the_model_and_the_force_limit():
    controller = Mpc(Limits(force=4))
    start = np.array([0.2, 0.2, 0.1, 0.1])
    states, forces = controller.plan(start)
    assert controller.answer.info.status == "solved"
    assert np.abs(forces).max() == pytest.approx(4, abs=0.01)
    np.testing.assert_allclose(states[0], start, atol=1e-3)
    a, b = cp.discretise(*cp.linearise(np.zeros(4)), 0.02)
    np.testing.assert_allclose(states[1:], states[:-1] @ a.T + np.outer(forces, b), atol=2e-3)


def test_moves_like_lqr_when_no_limit_is_near():
    _, by_lqr, _ = simulate(Lqr(), 5, 4)
    _, by_mpc, _ = simulate(Mpc(), 5, 4)
    assert np.abs(by_lqr[:, 0] - by_mpc[:, 0]).max() < 0.02


def test_stops_before_its_limit_where_lqr_does_not():
    def furthest(controller):
        return simulate(controller, 10, 4, cart=0.75)[1][:, 0].max()

    assert furthest(Lqr()) > 0.95
    assert furthest(Mpc()) < 0.905


def test_keeps_the_lean_limit_on_the_way_home():
    _, states, _ = simulate(Mpc(Limits(lean=5)), 0, 6, cart=0.8)
    assert np.degrees(np.abs(states[:, 1]).max()) < 5.2
    assert abs(states[-1, 0]) < 0.01


def test_stops_pushing_once_the_pole_has_fallen():
    controller = Mpc()
    assert controller.force(0, np.radians(70)) == 0
    assert controller.force(0, np.pi) == 0
