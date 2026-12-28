"""PID control of the cart pendulum: an angle loop inside a cart position loop.

    cart position -> [position loop] -> wanted lean -> [angle loop] -> force on the cart

Both loops see only the pole angle and the cart position. They work out the speeds
themselves, from how far each measurement moved since the last one.
"""

from dataclasses import dataclass

import numpy as np

from cart_pendulum import MAX_FORCE, PERIOD

MAX_LEAN = np.radians(10)  # the most lean the position loop may ask for


@dataclass(frozen=True)
class Gains:
    angle_p: float = 40.0  # N per rad of lean error
    angle_d: float = 6.0  # N per rad/s
    position_p: float = 0.15  # rad of lean per m from the centre
    position_i: float = 0.05  # rad of lean per m s
    position_d: float = 0.2  # rad of lean per m/s


class Pid:
    def __init__(self, gains: Gains = Gains()):
        self.gains = gains
        self.reset()

    def reset(self) -> None:
        """Forget the past. Call before each run."""
        self._last = None
        self._lean_from_i = 0.0

    def force(self, x: float, theta: float) -> float:
        """The force to apply until the next step, from the latest measurements."""
        last_x, last_theta = self._last or (x, theta)
        self._last = (x, theta)
        x_dot = (x - last_x) / PERIOD
        theta_dot = (theta - last_theta) / PERIOD
        g = self.gains

        # Position loop. To bring the cart back from the right, the pole must lean left.
        lean = -(g.position_p * x + g.position_d * x_dot) + self._lean_from_i
        wanted_lean = float(np.clip(lean, -MAX_LEAN, MAX_LEAN))

        # Angle loop. Leaning too far right needs a push to the right.
        push = g.angle_p * (theta - wanted_lean) + g.angle_d * theta_dot
        force = float(np.clip(push, -MAX_FORCE, MAX_FORCE))

        # Stop adding up while a limit is hit, or the total "winds up" and overshoots.
        if wanted_lean == lean and force == push:
            self._lean_from_i -= g.position_i * x * PERIOD
        return force
