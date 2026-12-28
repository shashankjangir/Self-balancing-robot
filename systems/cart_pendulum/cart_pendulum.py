"""Equations of motion of the cart pendulum, derived by hand (see the lesson notes).

State: [x, theta, x_dot, theta_dot]. theta = 0 is upright, positive leans to +x.
Written separately from model.xml so that each can be used to check the other.
"""

from pathlib import Path

import mujoco
import numpy as np

MODEL_PATH = Path(__file__).with_name("model.xml")

CART_MASS = 0.5  # kg
POLE_MASS = 0.2  # kg
POLE_COM = 0.3  # m, pivot to the pole's centre of mass
POLE_INERTIA = 0.006  # kg m^2, about the pole's centre of mass
CART_DAMPING = 0.1  # N s/m
HINGE_DAMPING = 0.001  # N m s/rad
GRAVITY = 9.81  # m/s^2


def load_model() -> mujoco.MjModel:
    # Read as text: MuJoCo's own file loading can fail on some Windows paths.
    return mujoco.MjModel.from_xml_string(MODEL_PATH.read_text(encoding="utf-8"))


def derivatives(state, force=0.0, cart_damping=CART_DAMPING, hinge_damping=HINGE_DAMPING):
    """Time derivative of the state, ignoring the rail limits."""
    _, theta, x_dot, theta_dot = state
    ml = POLE_MASS * POLE_COM
    coupling = ml * np.cos(theta)
    mass_matrix = np.array(
        [[CART_MASS + POLE_MASS, coupling], [coupling, POLE_INERTIA + ml * POLE_COM]]
    )
    forces = np.array(
        [
            force - cart_damping * x_dot + ml * np.sin(theta) * theta_dot**2,
            ml * GRAVITY * np.sin(theta) - hinge_damping * theta_dot,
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
