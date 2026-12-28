"""Checks the PID controller's behaviour, one claim of the lesson at a time."""

import numpy as np
import pytest

import cart_pendulum as cp
from lesson2_pid import ANGLE_ONLY, FULL, NO_I, P_ONLY
from pid import Gains, Pid
from trials import furthest_cart, recovery_time, simulate


def test_meets_the_targets():
    assert recovery_time(Pid(FULL)) <= 3
    assert furthest_cart(Pid(FULL)) <= 0.05


def test_pushes_towards_the_lean():
    assert Pid().force(0, 0.1) > 0
    assert Pid().force(0, -0.1) < 0


def test_left_and_right_are_mirror_images():
    _, right, _ = simulate(Pid(), 10, 2)
    _, left, _ = simulate(Pid(), -10, 2)
    np.testing.assert_allclose(right, -left, atol=1e-6)


def test_p_alone_keeps_swinging():
    times, states, _ = simulate(Pid(P_ONLY), 5, 4)
    assert np.abs(states[times > 3, 1]).max() > np.radians(2)


def test_angle_loop_alone_lets_the_cart_wander():
    _, states, _ = simulate(Pid(ANGLE_ONLY), 5, 6)
    assert np.abs(states[-1, 0]) > 0.3


def test_i_removes_the_offset_from_a_steady_push():
    _, without, _ = simulate(Pid(NO_I), 0, 20, side_push=1)
    _, with_i, _ = simulate(Pid(FULL), 0, 20, side_push=1)
    assert abs(without[-1, 0]) > 0.05
    assert abs(with_i[-1, 0]) < 0.01


def test_limits_the_force_and_does_not_wind_up():
    pid = Pid(Gains(position_i=1))
    for _ in range(1000):
        assert abs(pid.force(0.9, 1.0)) <= cp.MAX_FORCE
    assert pid._lean_from_i == 0


def test_reset_forgets_the_last_run():
    pid = Pid()
    first = pid.force(0.1, 0.05)
    pid.force(0.5, -0.2)
    pid.reset()
    assert pid.force(0.1, 0.05) == pytest.approx(first)


def test_follows_the_cascade_block_diagram():
    """The force worked out block by block, from results/diagram_cascade.svg."""
    pid, g, dt = Pid(), Gains(), cp.PERIOD
    x, theta = 0.02 * np.sin(np.arange(200) * 0.03), 0.03 * np.cos(np.arange(200) * 0.05)
    summed = 0.0
    for k in range(200):
        error = 0 - x[k]
        x_rate = (x[k] - x[k - 1]) / dt if k else 0
        theta_rate = (theta[k] - theta[k - 1]) / dt if k else 0
        lean = g.position_p * error + g.position_i * summed - g.position_d * x_rate
        force = g.angle_p * (theta[k] - lean) + g.angle_d * theta_rate
        assert pid.force(x[k], theta[k]) == pytest.approx(force)
        summed += error * dt
