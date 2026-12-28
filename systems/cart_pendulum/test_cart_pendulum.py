"""Checks that model.xml and the hand-derived equations describe the same system."""

import mujoco
import numpy as np
from scipy.integrate import solve_ivp

import cart_pendulum as cp


def simulate(model, start, duration, force=0.0):
    data = mujoco.MjData(model)
    data.qpos[:], data.qvel[:] = start[:2], start[2:]
    data.ctrl[0] = force
    states = [np.concatenate([data.qpos, data.qvel])]
    for _ in range(round(duration / model.opt.timestep)):
        mujoco.mj_step(model, data)
        states.append(np.concatenate([data.qpos, data.qvel]))
    return np.array(states)


def test_accelerations_match_at_random_states():
    model = cp.load_model()
    data = mujoco.MjData(model)
    rng = np.random.default_rng(0)
    for _ in range(1000):
        state = rng.uniform([-0.9, -np.pi, -3, -15], [0.9, np.pi, 3, 15])
        force = rng.uniform(-10, 10)
        data.qpos[:], data.qvel[:] = state[:2], state[2:]
        data.ctrl[0] = force
        mujoco.mj_forward(model, data)
        np.testing.assert_allclose(
            data.qacc, cp.derivatives(state, force)[2:], rtol=1e-8, atol=1e-8
        )


def test_fall_matches_independent_integration():
    start = np.array([0.0, np.radians(1), 0.0, 0.0])
    simulated = simulate(cp.load_model(), start, 4.0)
    times = np.linspace(0, 4.0, len(simulated))
    solved = solve_ivp(
        lambda _, s: cp.derivatives(s), (0, 4.0), start, t_eval=times, rtol=1e-10, atol=1e-12
    )
    assert solved.success
    np.testing.assert_allclose(simulated, solved.y.T, atol=1e-5)


def test_energy_is_conserved_without_damping():
    model = cp.load_model()
    model.dof_damping[:] = 0
    states = simulate(model, np.array([0.0, np.radians(1), 0.0, 0.0]), 4.0)
    _, theta, x_dot, theta_dot = states.T
    p = cp.DEFAULTS
    ml = p.pole_mass * p.pole_com
    energy = (
        0.5 * (p.cart_mass + p.pole_mass) * x_dot**2
        + ml * np.cos(theta) * x_dot * theta_dot
        + 0.5 * (p.pole_inertia + ml * p.pole_com) * theta_dot**2
        + ml * p.gravity * np.cos(theta)
    )
    assert np.ptp(energy) < 1e-6


def test_exactly_upright_is_an_equilibrium_but_unstable():
    np.testing.assert_allclose(cp.derivatives(np.zeros(4)), 0)
    assert np.linalg.eigvals(cp.upright_matrix()).real.max() > 1


def test_force_and_rail_limits():
    model = cp.load_model()
    # A command far above the limit acts as 10 N.
    np.testing.assert_allclose(
        simulate(model, np.zeros(4), 0.1, force=1000), simulate(model, np.zeros(4), 0.1, force=10)
    )
    # Pushed for 3 s, the cart is stopped at the end of the rail.
    x = simulate(model, np.zeros(4), 3.0, force=10)[:, 0]
    assert 0.95 < x.max() < 1.05


def test_changed_parameters_still_match_the_equations():
    params = cp.Params(1.7, 0.45, 1.1, 0.8, 0.02, 3.7)
    model = cp.load_model()
    cp.apply_params(model, params)
    data = mujoco.MjData(model)
    rng = np.random.default_rng(1)
    for _ in range(200):
        state = rng.uniform([-0.9, -np.pi, -3, -15], [0.9, np.pi, 3, 15])
        data.qpos[:], data.qvel[:] = state[:2], state[2:]
        data.ctrl[0] = force = rng.uniform(-10, 10)
        mujoco.mj_forward(model, data)
        np.testing.assert_allclose(
            data.qacc, cp.derivatives(state, force, params)[2:], rtol=1e-8, atol=1e-8
        )


def test_transfer_functions_in_the_notes():
    """Theta/F = -4.55 / (s^2 - 31.2) and X/F = 1.82 (s^2 - 24.5) / (s^2 (s^2 - 31.2))."""
    free = cp.Params(cart_damping=0, hinge_damping=0)
    eps = 1e-6

    def slope(state, force):
        step = cp.derivatives(state * eps, force * eps, free)
        return (step - cp.derivatives(-state * eps, -force * eps, free)) / (2 * eps)

    a = np.array([slope(unit, 0) for unit in np.eye(4)]).T
    b = slope(np.zeros(4), 1)
    for s in (1 + 2j, 3j, 10.0):
        x, theta, _, _ = np.linalg.solve(s * np.eye(4) - a, b)
        np.testing.assert_allclose(theta, -4.545 / (s**2 - 31.21), rtol=2e-3)
        np.testing.assert_allclose(
            x, 1.818 * (s**2 - 24.53) / (s**2 * (s**2 - 31.21)), rtol=2e-3
        )
