"""A Kalman filter for the cart pendulum, and LQR control that uses its estimates.

Every control step it does two things:
    predict: move the last estimate forward with the model and the force that was applied
    correct: shift that prediction part of the way towards what the sensors say
"""

from dataclasses import dataclass

import numpy as np

import cart_pendulum as cp
from lqr import Lqr, Tolerances

SENSES = np.eye(2, 4)  # the sensors see x and theta, but not the speeds


@dataclass(frozen=True)
class Trust:
    """How far off the filter believes each source to be (one standard deviation)."""

    position: float = 0.002  # m, position sensor
    angle: float = 0.5  # degrees, angle sensor
    push: float = 1.0  # N, pushes on the cart that the model does not know about


class KalmanFilter:
    def __init__(self, trust: Trust = Trust()):
        self.trust = trust
        self.a, self.b = cp.discretise(*cp.linearise(np.zeros(4)))
        self.reset()

    def reset(self) -> None:
        self.estimate = None
        self.covariance = None  # how unsure the estimate is, and how its errors go together
        self.gain = None

    def update(self, x: float, theta: float, last_force: float) -> np.ndarray:
        """The best estimate of the state, given the newest measurement."""
        measured = np.array([x, theta])
        noise = np.diag([self.trust.position, np.radians(self.trust.angle)]) ** 2
        if self.estimate is None:
            predicted = np.array([x, theta, 0.0, 0.0])
            covariance = np.diag([noise[0, 0], noise[1, 1], 0.5**2, 1.0**2])
        else:
            predicted = self.a @ self.estimate + self.b * last_force
            unknown = np.outer(self.b, self.b) * self.trust.push**2
            covariance = self.a @ self.covariance @ self.a.T + unknown
        # The gain is near 1 where the sensor is better than the prediction, and near 0
        # where it is worse.
        spread = SENSES @ covariance @ SENSES.T + noise
        self.gain = np.linalg.solve(spread, SENSES @ covariance).T
        surprise = measured - SENSES @ predicted
        self.estimate = predicted + self.gain @ surprise
        # Equal on paper to `keep @ covariance`, but that version slowly loses its symmetry to
        # rounding, and an unstable system like this one blows the error up.
        keep = np.eye(4) - self.gain @ SENSES
        self.covariance = keep @ covariance @ keep.T + self.gain @ noise @ self.gain.T
        return self.estimate


class LqrKalman:
    """LQR acting on the filter's estimates. Together these are known as LQG control."""

    def __init__(self, trust: Trust = Trust(), tolerances: Tolerances = Tolerances()):
        self.lqr = Lqr(tolerances)
        self.filter = KalmanFilter(trust)
        self.reset()

    def reset(self) -> None:
        """Forget the past. Call before each run."""
        self.filter.reset()
        self._force = 0.0

    def force(self, x: float, theta: float) -> float:
        """The force to apply until the next step, from the latest measurements."""
        self._force = self.lqr.push(self.filter.update(x, theta, self._force))
        return self._force
