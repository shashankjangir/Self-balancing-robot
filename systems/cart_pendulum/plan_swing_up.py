"""Trajectory optimisation: finds the gentlest motion that swings the pole up in a fixed time.

The motion is cut into short pieces. The optimiser chooses every state and force at the
joints between them, at once, and must obey:
    - the equations of motion across every piece (direct collocation, trapezoid rule)
    - start hanging still at the centre, end upright and still at the centre
    - the rail and force limits, with some room left for feedback
Among all motions that do, it picks the one with the least total force squared.
"""

from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy.optimize import minimize

import cart_pendulum as cp

PLAN_PATH = Path(__file__).with_name("results") / "swing_up_plan.csv"
DURATION = 2.5  # s
PIECES = 60
PLAN_FORCE = 8.0  # N, leaving 2 N of the motor for corrections
PLAN_TRAVEL = 0.7  # m each way, leaving 0.3 m of rail
HANGING, UPRIGHT = np.array([0, np.pi, 0, 0]), np.zeros(4)


def gaps(states, forces, step):
    """How far each piece is from obeying the equations of motion. All zero for a real motion."""
    slopes = cp.derivatives(states, forces)
    return states[:, 1:] - states[:, :-1] - step / 2 * (slopes[:, 1:] + slopes[:, :-1])


def plan(seed=0, duration=DURATION, pieces=PIECES):
    """The best motion near one first guess. Returns times (n,), states (4, n) and forces (n,)."""
    n = pieces + 1
    step = duration / pieces
    ends = np.r_[np.arange(4) * n, np.arange(4) * n + pieces]  # where start and end states sit
    wanted = np.r_[HANGING, UPRIGHT]

    def split(z):
        return z[: 4 * n].reshape(4, n), z[4 * n :]

    def cost(z):
        force = z[4 * n :]
        return step * force @ force, np.r_[np.zeros(4 * n), 2 * step * force]

    def rules(z):
        return np.r_[gaps(*split(z), step).ravel(), z[ends] - wanted]

    def rules_slope(z):
        """Each gap depends only on the states and forces at its two ends."""
        a, b = cp.linearise(*split(z))
        slope = np.zeros((4 * pieces + 8, 5 * n))
        k = np.arange(pieces)
        for i in range(4):
            row = i * pieces + k
            for j in range(4):
                slope[row, j * n + k] = -step / 2 * a[i, j, :-1] - (i == j)
                slope[row, j * n + k + 1] = -step / 2 * a[i, j, 1:] + (i == j)
            slope[row, 4 * n + k] = -step / 2 * b[i, :-1]
            slope[row, 4 * n + k + 1] = -step / 2 * b[i, 1:]
        slope[4 * pieces + np.arange(8), ends] = 1
        return slope

    # First guess: turn from hanging to upright, with random swings on the way and a random
    # wave of force. It breaks the rules; the optimiser repairs it.
    rng = np.random.default_rng(seed)
    along = np.linspace(0, 1, n)
    guess = np.linspace(HANGING, UPRIGHT, n).T
    guess[1] += rng.uniform(0, 2) * np.sin(2 * np.pi * rng.integers(1, 4) * along)
    wave = rng.uniform(-3, 3) * np.sin(2 * np.pi * rng.uniform(0.5, 3) * along + rng.uniform(0, 6))
    limits = [(-PLAN_TRAVEL, PLAN_TRAVEL)] * n + [(None, None)] * 3 * n
    limits += [(-PLAN_FORCE, PLAN_FORCE)] * n
    found = minimize(
        cost, np.r_[guess.ravel(), wave], jac=True, method="SLSQP", bounds=limits,
        constraints={"type": "eq", "fun": rules, "jac": rules_slope},
        options={"maxiter": 500, "ftol": 1e-6},
    )  # fmt: skip
    if not found.success:
        raise RuntimeError(f"No swing-up found: {found.message}")
    states, forces = split(found.x)
    return np.linspace(0, duration, n), states, forces


def effort(times, forces):
    """The optimiser's score: force squared, added up over time (N^2 s)."""
    return float(np.sum(forces**2) * (times[1] - times[0]))


def best_plan(seeds=range(6)):
    """An optimiser only finds the best motion near its guess, so try several and compare."""
    with ProcessPoolExecutor(max_workers=3) as pool:
        plans = list(pool.map(plan, seeds))
    for seed, (times, _, forces) in zip(seeds, plans):
        print(f"Guess {seed}: effort {effort(times, forces):.2f} N^2 s")
    return min(plans, key=lambda found: effort(found[0], found[2]))


def save(times, states, forces):
    table = np.column_stack([times, states.T, forces])
    header = "time_s,x_m,theta_rad,x_dot_m_s,theta_dot_rad_s,force_N"
    np.savetxt(PLAN_PATH, table, "%.6f", ",", header=header, comments="")


def load():
    table = np.loadtxt(PLAN_PATH, delimiter=",", skiprows=1)
    return table[:, 0], table[:, 1:5].T, table[:, 5]


if __name__ == "__main__":
    save(*best_plan())
