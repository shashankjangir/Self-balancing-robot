"""Two ways to swing the pole up from hanging, both finishing with LQR to balance it.

EnergySwingUp   pushes in time with the swing until the pole has just enough energy
PlannedSwingUp  follows the motion found by plan_swing_up.py, correcting any drift
"""

import numpy as np
from scipy.interpolate import CubicHermiteSpline

import cart_pendulum as cp
from lqr import Lqr, Tolerances, cost_matrices, design
from plan_swing_up import HANGING, load

FALL_RATE = 5.5  # 1/s, how fast a small lean grows (lesson 1)
CATCH = np.radians(15)
LOST = np.radians(45)


def can_catch(state):
    """Is the pole near upright, and is its speed taking it there and not past?

    With no push, a lean grows like (theta + theta_dot / FALL_RATE), so a pole moving
    towards upright at just the right speed is easy to catch.
    """
    _, theta, _, theta_dot = state
    lean = cp.wrap(theta)
    return abs(lean) < 2 * CATCH and abs(lean + theta_dot / FALL_RATE) < CATCH


class SwingUp:
    """Shared by both: measure, then either balance or do whatever `swing` says."""

    def __init__(self):
        self.balance = Lqr()
        self.reset()

    def reset(self) -> None:
        """Forget the past. Call before each run."""
        self._speeds = cp.Speeds()
        self.balancing = False

    def force(self, x: float, theta: float) -> float:
        """The force to apply until the next step, from the latest measurements."""
        state = self._speeds.state(x, theta)
        state[1] = cp.wrap(theta)
        if self.balancing and abs(state[1]) > LOST:
            self.balancing = False
        elif not self.balancing and can_catch(state):
            self.balancing = True
        push = self.balance.push(state) if self.balancing else self.swing(state)
        return float(np.clip(push, -cp.MAX_FORCE, cp.MAX_FORCE))


class EnergySwingUp(SwingUp):
    PUMP = 60.0  # m/s^2 of cart acceleration per (J of missing energy x rad/s of swing)
    HARDEST = 6.0  # m/s^2
    HOME_P, HOME_D = 4.0, 2.0  # pull the cart back to the centre: 1/s^2 and 1/s

    def swing(self, state) -> float:
        x, theta, x_dot, theta_dot = state
        p = cp.DEFAULTS
        ml = p.pole_mass * p.pole_com
        inertia = p.pole_inertia + ml * p.pole_com
        # Energy of the pole, measured from standing still upright. Hanging still is -1.18 J.
        energy = 0.5 * inertia * theta_dot**2 + ml * p.gravity * (np.cos(theta) - 1)
        rhythm = theta_dot * np.cos(theta)
        if abs(rhythm) < 0.05 and energy < -1.9 * ml * p.gravity:
            rhythm = 0.05  # hanging still: nothing to push in time with, so just start
        acceleration = np.clip(self.PUMP * energy * rhythm, -self.HARDEST, self.HARDEST)
        acceleration -= self.HOME_P * x + self.HOME_D * x_dot
        # The force that gives the cart this acceleration, from the equations of motion.
        still = cp.derivatives(state)[2]
        per_newton = cp.derivatives(state, 1.0)[2] - still
        return (acceleration - still) / per_newton


class PlannedSwingUp(SwingUp):
    FEEDBACK = True  # switched off in the lesson, to show what happens without it

    def __init__(self):
        times, states, forces = load()
        self.times = np.arange(0, times[-1], cp.PERIOD)
        spline = CubicHermiteSpline(times, states.T, cp.derivatives(states, forces).T)
        self.states = spline(self.times)
        self.forces = np.interp(self.times, times, forces)
        self.gains = self._gains_along_the_plan()
        self.settle_gains, _ = design(about=HANGING)
        super().__init__()

    def _gains_along_the_plan(self):
        """LQR again, but with a different A, B and best gain at every step of the motion."""
        q, r = cost_matrices(Tolerances())
        _, p = design()  # at the end of the plan, the balancing controller takes over
        gains = np.zeros((len(self.times), 4))
        for k in reversed(range(len(self.times))):  # each best step depends on what comes after
            a, b = cp.discretise(*cp.linearise(self.states[k], self.forces[k]))
            gains[k] = (b @ p @ a) / (r + b @ p @ b)
            p = q + a.T @ p @ (a - np.outer(b, gains[k]))
        return gains

    def reset(self) -> None:
        super().reset()
        self._step = None  # which step of the plan we are on, if any

    def swing(self, state) -> float:
        if self._step is None:
            error = state - HANGING
            error[1] = cp.wrap(error[1])
            if np.any(np.abs(error) > [0.02, np.radians(2), 0.05, np.radians(10)]):
                return -self.settle_gains @ error  # the plan starts from rest, so stop the swing
            self._step = 0
        step = self._step
        error = state - self.states[step]
        error[1] = cp.wrap(error[1])
        self._step = step + 1 if step + 1 < len(self.times) else None
        if self.FEEDBACK and abs(error[1]) > LOST:
            self._step = None  # knocked off the plan: settle and start again
        return self.forces[step] - (self.gains[step] @ error if self.FEEDBACK else 0)
