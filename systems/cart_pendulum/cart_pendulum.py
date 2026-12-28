"""Equations of motion of the cart pendulum, derived by hand (see the lesson notes).

State: [x, theta, x_dot, theta_dot]. theta = 0 is upright, positive leans to +x.
Written separately from model.xml so that each can be used to check the other.
"""

from dataclasses import dataclass
from pathlib import Path

import mujoco
import numpy as np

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
    """Time derivative of the state, ignoring the rail limits."""
    _, theta, x_dot, theta_dot = state
    ml = params.pole_mass * params.pole_com
    coupling = ml * np.cos(theta)
    mass_matrix = np.array(
        [
            [params.cart_mass + params.pole_mass, coupling],
            [coupling, params.pole_inertia + ml * params.pole_com],
        ]
    )
    forces = np.array(
        [
            force - params.cart_damping * x_dot + ml * np.sin(theta) * theta_dot**2,
            ml * params.gravity * np.sin(theta) - params.hinge_damping * theta_dot,
        ]
    )
    x_ddot, theta_ddot = np.linalg.solve(mass_matrix, forces)
    return np.array([x_dot, theta_dot, x_ddot, theta_ddot])


def upright_matrix():
    """A in d(state)/dt = A @ state, for small motions about upright with no force."""
    eps = 1e-6
    columns = [
        (derivatives(eps * unit) - derivatives(-eps * unit)) / (2 * eps) for unit in np.eye(4)
    ]
    return np.array(columns).T
