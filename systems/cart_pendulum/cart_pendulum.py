"""Equations of motion of the cart pendulum, derived by hand (see the lesson notes).

State: [x, theta, x_dot, theta_dot]. theta = 0 is upright, positive leans to +x.
Written separately from model.xml so that each can be used to check the other.
"""

from dataclasses import dataclass
from pathlib import Path

import mujoco
import numpy as np
from scipy.linalg import expm

MODEL_PATH = Path(__file__).with_name("model.xml")
MAX_FORCE = 10.0  # N, the limit of the motor in model.xml
PERIOD = 0.004  # s between control steps: 250 times a second


@dataclass(frozen=True)
class Params:
    cart_mass: float = 0.5  # kg
    pole_mass: float = 0.2  # kg
    pole_length: float = 0.6  # m, a uniform rod
    cart_damping: float = 0.1  # N s/m
    hinge_damping: float = 0.001  # N m s/rad
    gravity: float = 9.81  # m/s^2

    @property
    def pole_com(self) -> float:
        """Distance from the hinge to the pole's centre of mass."""
        return self.pole_length / 2

    @property
    def pole_inertia(self) -> float:
        """Inertia of the pole about its centre of mass."""
        return self.pole_mass * self.pole_length**2 / 12


DEFAULTS = Params()


def load_model() -> mujoco.MjModel:
    # Read as text: MuJoCo's own file loading can fail on some Windows paths.
    return mujoco.MjModel.from_xml_string(MODEL_PATH.read_text(encoding="utf-8"))


def apply_params(model: mujoco.MjModel, params: Params) -> None:
    """Give a loaded model new physical values, including the pole's drawn length."""
    cart, pole = model.body("cart").id, model.body("pole").id
    model.body_mass[cart] = params.cart_mass
    model.body_mass[pole] = params.pole_mass
    model.body_ipos[pole] = [0, 0, params.pole_com]
    model.body_inertia[pole] = [params.pole_inertia, params.pole_inertia, 1e-5]
    model.dof_damping[:] = [params.cart_damping, params.hinge_damping]
    model.opt.gravity[:] = [0, 0, -params.gravity]
    rod = model.geom("pole").id
    model.geom_pos[rod] = [0, 0, params.pole_com]
    model.geom_size[rod][1] = params.pole_com
    # Recompute what MuJoCo derives from masses. It overwrites the data it is given.
    mujoco.mj_setConst(model, mujoco.MjData(model))


def derivatives(state, force=0.0, params=DEFAULTS):
    """Time derivative of the state, ignoring the rail limits.

    Also works on many states at once: give arrays of shape (4, n) and (n,).
    """
    _, theta, x_dot, theta_dot = state
    ml = params.pole_mass * params.pole_com
    # The two equations of motion, as mass matrix @ accelerations = forces.
    total = params.cart_mass + params.pole_mass
    coupling = ml * np.cos(theta)
    inertia = params.pole_inertia + ml * params.pole_com
    on_cart = force - params.cart_damping * x_dot + ml * np.sin(theta) * theta_dot**2
    on_pole = ml * params.gravity * np.sin(theta) - params.hinge_damping * theta_dot
    determinant = total * inertia - coupling**2
    x_ddot = (inertia * on_cart - coupling * on_pole) / determinant
    theta_ddot = (total * on_pole - coupling * on_cart) / determinant
    return np.array([x_dot, theta_dot, x_ddot, theta_ddot])


def linearise(state, force=0.0):
    """A and B in d(change)/dt = A @ change + B * extra force, for small changes about a state.

    For many states at once the results have shapes (4, 4, n) and (4, n).
    """
    eps = 1e-6
    state = np.asarray(state, dtype=float)
    columns = []
    for i in range(4):
        step = np.zeros_like(state)
        step[i] = eps
        slope = derivatives(state + step, force) - derivatives(state - step, force)
        columns.append(slope / (2 * eps))
    b = (derivatives(state, force + eps) - derivatives(state, force - eps)) / (2 * eps)
    return np.stack(columns, axis=1), b


def upright_matrix():
    """A for small motions about upright with no force."""
    return linearise(np.zeros(4))[0]


def discretise(a, b, period=PERIOD):
    """The same system seen once per control step, with the force held constant in between."""
    both = np.zeros((5, 5))
    both[:4, :4], both[:4, 4] = a, b
    stepped = expm(both * period)
    return stepped[:4, :4], stepped[:4, 4]


class Speeds:
    """Works out the speeds from how far each measurement moved since the last one."""

    def __init__(self):
        self._last = None

    def state(self, x: float, theta: float) -> np.ndarray:
        """[x, theta, x_dot, theta_dot]. The speeds are 0 on the first call."""
        last_x, last_theta = self._last or (x, theta)
        self._last = (x, theta)
        return np.array([x, theta, (x - last_x) / PERIOD, wrap(theta - last_theta) / PERIOD])


def wrap(angle):
    """The same direction as an angle from -pi up to pi."""
    return (angle + np.pi) % (2 * np.pi) - np.pi
