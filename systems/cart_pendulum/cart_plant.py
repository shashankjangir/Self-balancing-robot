"""The cart pendulum as a Plant, so that the shared trainer and the dashboard can use it.

Lessons 1 to 6 were written before the shared code in common/, and keep their own versions.
"""

import sys
from pathlib import Path

import numpy as np

sys.path.append(str(Path(__file__).parents[2] / "common"))

import cart_pendulum as cp  # noqa: E402
from lqr import Tolerances  # noqa: E402
from plant import Plant  # noqa: E402


class CartPendulum(Plant):
    Params = cp.Params
    states = ("x_m", "theta_rad", "x_dot_m_s", "theta_dot_rad_s")
    angles = (1,)
    limits = np.array([cp.MAX_FORCE])
    period = cp.PERIOD
    seen = np.eye(2, 4)
    noise = np.array([0.002, np.radians(0.5)])  # lesson 4
    rates = {2: 0, 3: 1}
    tolerances = np.array([Tolerances.position, np.radians(Tolerances.angle), np.inf, np.inf])
    input_tolerances = np.array([Tolerances.force])
    state_limits = {0: 0.9, 1: np.radians(30)}
    unknown_push = np.array([1.0])

    tasks = {
        "balance": "Start with a lean of up to 20° and bring the pole and cart to the middle.",
        "swing-up": "Start anywhere, mostly hanging, and learn to swing up and balance.",
    }
    fail_at = {0: 0.95, 1: np.radians(45)}

    def load(self):
        model = cp.load_model()
        cp.apply_params(model, self.params)
        return model

    def derivatives(self, state, inputs):
        return cp.derivatives(state, inputs[0], self.params)

    def read(self, model, data):
        return np.concatenate([data.qpos, data.qvel])

    def write(self, model, data, state):
        data.qpos[:], data.qvel[:] = state[:2], state[2:]

    def start_states(self, task, count, rng):
        if task == "balance":
            most = np.array([0.5, np.radians(20), 0.5, 1.0])[:, None]
            return rng.uniform(-most, most, (4, count))
        start = rng.uniform(-1, 1, (4, count)) * np.array([0.3, 0.2, 0.3, 0.5])[:, None]
        start[1] += np.where(rng.random(count) < 0.7, np.pi, rng.uniform(-np.pi, np.pi, count))
        return start

    def reward(self, state, inputs, task):
        if task == "balance":
            return super().reward(state, inputs, task)
        x, theta, x_dot, theta_dot = state
        upright = (1 + np.cos(theta)) / 2
        calm = np.exp(-(x**2) / 0.5 - 0.02 * theta_dot**2 * upright**4 - 0.1 * x_dot**2 * upright**4)
        return upright**2 * (0.3 + 0.7 * calm) * (1 - 0.1 * (inputs[0] / cp.MAX_FORCE) ** 2)

    def failed(self, state, task):
        if task == "balance":
            return super().failed(state, task)
        return (np.abs(state[0]) > self.fail_at[0]) | (np.abs(state[3]) > 25)
