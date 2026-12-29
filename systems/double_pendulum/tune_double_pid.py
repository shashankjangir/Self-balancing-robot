"""Searches for the best PID gains on one angle, with a PD loop on the cart. About a minute.

The score is LQR's own cost (error and force, added up over 4 s) from two leans of 3 degrees,
so the comparison in the lessons is a fair one. It uses the linear model, one step at a time.
"""

import numpy as np
from scipy.optimize import differential_evolution

import double_pendulum as dp

LEANS = np.radians([[0, 3, 3, 0, 0, 0, 0], [0, 3, -3, 0, 0, 0, 0]]).T


def closed_loop(plant, watch, gains):
    """One step of cart, rods and the I term's sum, and the row that gives the force."""
    a, b = dp.discretise(*plant.linearise(), plant.period)
    p, i, d, cart_p, cart_d = gains
    seen = np.array([0, *watch, 0, 0, 0])
    speed = np.array([0, 0, 0, 0, *watch])
    row = p * seen + d * speed + cart_p * np.eye(6)[0] + cart_d * np.eye(6)[3]
    row = np.append(row, i)
    step = np.block([[a, np.zeros((6, 1))], [seen * plant.period, np.ones((1, 1))]])
    return step + np.append(b, [[0]], axis=0) @ row[None], row


def growth(plant, watch, gains):
    """How fast the worst error grows, in 1/s. Negative means that it dies out.

    The I term's sum may settle at any value, so its own mode, which never changes, is left out.
    """
    sizes = np.linalg.eigvals(closed_loop(plant, watch, gains)[0])
    others = np.delete(sizes, np.argmin(np.abs(sizes - 1)))
    return np.log(np.abs(others).max()) / plant.period


def cost(plant, watch, gains, doublings=10):
    step, row = closed_loop(plant, watch, gains)
    q, r = dp.cost_matrices(plant.tolerances, plant.input_tolerances)
    total = np.zeros((7, 7))
    total[:6, :6] = q
    total += r[0, 0] * np.outer(row, row)
    for _ in range(doublings):  # the cost of 1, 2, 4 ... 1024 steps
        total = total + step.T @ total @ step
        step = step @ step
    return np.trace(LEANS.T @ total @ LEANS)


def tune(plant, watch, seed=0):
    """Gains are searched on a scale that covers 0.01 as finely as 1000, with either sign."""

    def score(z):
        gains = np.sinh(z)
        rate = growth(plant, watch, gains)
        return 30 + rate if rate > 3 else np.log(cost(plant, watch, gains))  # get stable first

    found = differential_evolution(
        score, [(-8, 8)] * 5,
        seed=seed, maxiter=400, popsize=20, tol=1e-9,
    )  # fmt: skip
    return np.sinh(found.x)


if __name__ == "__main__":
    plant = dp.DoublePendulum()
    for name, watch in {name: found.watch for name, found in dp.GAINS.items()}.items():
        gains = min((tune(plant, watch, seed) for seed in range(2)), key=lambda g: cost(plant, watch, g))
        print(
            f"{name}: P, I, D, cart P, cart D = {np.round(gains, 2)}, "
            f"cost {cost(plant, watch, gains):.4g}, growth {growth(plant, watch, gains):.2f}/s",
            flush=True,
        )
