"""LQR control of the cart pendulum: one push worked out from the whole state at once.

    force = -(k1 * x + k2 * theta + k3 * x_dot + k4 * theta_dot)

You do not choose the four gains. You say how much error and force you will tolerate,
and the maths finds the gains with the lowest total cost.
"""

from dataclasses import dataclass

import numpy as np
from scipy.linalg import solve_discrete_are

import cart_pendulum as cp


@dataclass(frozen=True)
class Tolerances:
    """Errors of these sizes count as equally bad. A smaller number means caring more."""

    position: float = 0.1  # m
    angle: float = 5.0  # degrees
    force: float = 2.0  # N


def cost_matrices(tolerances):
    """Q and R in: cost = sum of (state @ Q @ state + R * force^2) over all control steps."""
    q = np.diag([tolerances.position**-2, np.radians(tolerances.angle) ** -2, 0, 0])
    return q, tolerances.force**-2


def design(tolerances=Tolerances(), about=np.zeros(4)):
    """The best gains near a resting state, and the cost matrix P (cost to come = s @ P @ s)."""
    a, b = cp.discretise(*cp.linearise(about))
    q, r = cost_matrices(tolerances)
    p = solve_discrete_are(a, b[:, None], q, np.array([[r]]))
    return (b @ p @ a) / (r + b @ p @ b), p


class Lqr:
    def __init__(self, tolerances: Tolerances = Tolerances()):
        self.tolerances = tolerances
        self.reset()

    @property
    def tolerances(self) -> Tolerances:
        return self._tolerances

    @tolerances.setter
    def tolerances(self, tolerances: Tolerances) -> None:
        self._tolerances = tolerances
        self.gains, _ = design(tolerances)

    def reset(self) -> None:
        """Forget the past. Call before each run."""
        self._speeds = cp.Speeds()

    def force(self, x: float, theta: float) -> float:
        """The force to apply until the next step, from the latest measurements."""
        return self.push(self._speeds.state(x, theta))

    def push(self, state) -> float:
        return float(np.clip(-self.gains @ state, -cp.MAX_FORCE, cp.MAX_FORCE))
