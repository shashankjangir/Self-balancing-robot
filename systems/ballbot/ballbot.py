"""A robot that balances on one ball: its equations, MuJoCo model, sensors, limits and PID.

The world's z axis points up. lean_x is how far the body leans towards +x, lean_y towards +y.
Input 0 is the motor torque that rolls the ball towards +x, input 1 towards +y.

The real machine turns the ball with three omniwheels. Here that contact is idealised: the
motors act straight between the body and the ball. wheel_torques() says what the wheels would do.
"""

import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np

sys.path.append(str(Path(__file__).parents[2] / "common"))
import planning  # noqa: E402
from control import Law, Lqr  # noqa: E402
from plant import Plant  # noqa: E402

RESULTS = Path(__file__).with_name("results")
MOVES = ("move", "diagonal")  # the saved plans: 1 m along x, and 1 m halfway between x and y

# The three wheels touch the ball 45 degrees down from its top, a third of a turn apart.
WHEEL_RADIUS = 0.05  # m
WHEEL_ANGLE = np.radians(45)
WHEEL_TURNS = np.radians([90, 210, 330])
WHEEL_LIMIT = 2.0  # N m, the most that each wheel's motor can give
CUTOFF = np.radians(45)  # the motors switch off when the body leans further than this


def wheel_torques(ball_torque):
    """Torque of each wheel's motor that together turn the ball with this torque (x, y, z)."""
    x, y, z = ball_torque
    tilt = -2 / (3 * np.cos(WHEEL_ANGLE)) * (x * np.cos(WHEEL_TURNS) + y * np.sin(WHEEL_TURNS))
    return WHEEL_RADIUS / Ballbot.Params.ball_radius * (tilt + z / (3 * np.sin(WHEEL_ANGLE)))


def tilt(states):
    """The angle between the body and straight up, whichever way it leans. States: (..., 8)."""
    return np.arctan(np.hypot(np.tan(states[..., 2]), np.tan(states[..., 3])))


def leaning(degrees, direction=0.0):
    """Still, at the centre, with the body leaning this far in this direction (degrees)."""
    lean, turn = np.tan(np.radians(degrees)), np.radians(direction)
    state = np.zeros(8)
    state[2:4] = np.arctan([lean * np.cos(turn), lean * np.sin(turn)])
    return state


class Ballbot(Plant):
    states = ("x_m", "y_m", "lean_x_rad", "lean_y_rad",
              "x_dot_m_s", "y_dot_m_s", "lean_x_dot_rad_s", "lean_y_dot_rad_s")  # fmt: skip
    angles = (2, 3)
    limits = np.array([3.0, 3.0])  # N m, see wheel_torques and lesson 1

    # Wheel encoders give the position, an inertial sensor the leans and how fast they change.
    seen = np.eye(8)[[0, 1, 2, 3, 6, 7]]
    noise = np.array([0.002, 0.002, *np.radians([0.5, 0.5, 1.0, 1.0])])
    rates = {4: 0, 5: 1}

    tolerances = np.array([0.1, 0.1, *np.radians([5, 5]), *[np.inf] * 4])
    input_tolerances = np.array([1.0, 1.0])
    state_limits = {2: np.radians(12), 3: np.radians(12)}
    unknown_push = np.array([0.3, 0.3])

    tasks = {"balance": "Start with a lean, stay upright and return to the centre"}
    fail_at = {0: 2.0, 1: 2.0, 2: np.radians(30), 3: np.radians(30)}

    @dataclass(frozen=True)
    class Params:
        ball_radius: float = 0.11  # m
        ball_mass: float = 2.5  # kg, a hollow ball
        body_mass: float = 9.0  # kg
        com_height: float = 0.40  # m, from the ball's centre to the body's centre of mass
        ball_friction: float = 0.02  # N m s/rad, between the body and the turning ball
        gravity: float = 9.81  # m/s^2

    BODY_SPREAD = 0.21  # m, radius of gyration: the body's inertia is mass x spread^2

    def _inertias(self):
        """The terms of the equations: rolling mass, m l, and inertia about the ball's centre."""
        p = self.params
        rolling = p.body_mass + p.ball_mass * (1 + 2 / 3)  # a hollow ball: I / r^2 = 2/3 m
        about_ball = p.body_mass * (self.BODY_SPREAD**2 + p.com_height**2)
        return rolling, p.body_mass * p.com_height, about_ball

    def derivatives(self, state, inputs):
        """The same planar equations twice: once for x and lean_x, once for y and lean_y."""
        p = self.params
        rolling, ml, about_ball = self._inertias()
        lean, speed, lean_rate = state[2:4], state[4:6], state[6:8]
        sin, cos = np.sin(lean), np.cos(lean)
        torque = inputs - p.ball_friction * (speed / p.ball_radius - lean_rate)
        push = torque / p.ball_radius + ml * sin * lean_rate**2
        turn = ml * p.gravity * sin - torque
        size = rolling * about_ball - (ml * cos) ** 2
        speed_up = (about_ball * push - ml * cos * turn) / size
        lean_up = (rolling * turn - ml * cos * push) / size
        return np.concatenate([speed, lean_rate, speed_up, lean_up])

    def circle(self, time, radius, period):
        """The state while rolling round a circle about the centre."""
        p, (rolling, ml, about_ball) = self.params, self._inertias()
        turn = 2 * np.pi / period
        where = radius * np.array([np.cos(turn * time), np.sin(turn * time)])
        speed = radius * turn * np.array([-np.sin(turn * time), np.cos(turn * time)])
        # Turning needs a steady lean inwards. This is the linear model solved for that lean.
        inwards = -(turn**2) * (rolling * p.ball_radius + ml)
        inwards /= ml * p.gravity + (ml * p.ball_radius + about_ball) * turn**2
        return np.concatenate([where, inwards * where, speed, inwards * speed])

    # MuJoCo. The body is the free part and the ball hangs on a ball joint at its own centre, so
    # qpos starts with the ball's centre and the body's orientation.

    def read(self, model, data):
        w, x, y, z = data.qpos[3:7].tolist()
        across = 1 - 2 * (y * y + z * z), 2 * (x * y + w * z), 2 * (x * z - w * y)
        ahead = 2 * (x * y - w * z), 1 - 2 * (x * x + z * z), 2 * (y * z + w * x)
        up = 2 * (x * z + w * y), 2 * (y * z - w * x), 1 - 2 * (x * x + y * y)
        vx, vy, _, spin_x, spin_y, _ = data.qvel[:6].tolist()
        dx, dy, dz = (spin_y * a - spin_x * b for a, b in zip(across, ahead))  # how `up` moves
        return np.array([
            data.qpos[0], data.qpos[1], np.arctan2(up[0], up[2]), np.arctan2(up[1], up[2]), vx, vy,
            (dx * up[2] - up[0] * dz) / max(up[0] ** 2 + up[2] ** 2, 1e-9),
            (dy * up[2] - up[1] * dz) / max(up[1] ** 2 + up[2] ** 2, 1e-9),
        ])  # fmt: skip

    def write(self, model, data, state):
        """Facing forwards, with the ball on the floor and rolling without slipping."""
        state = np.asarray(state, dtype=float)
        radius = self.params.ball_radius
        slope = np.array([*np.tan(state[2:4]), 1.0]) * np.sign(np.cos(state[2]))
        size = np.linalg.norm(slope)
        up = slope / size
        change = np.array([*state[6:8] / np.cos(state[2:4]) ** 2, 0.0]) * np.sign(slope[2]) / size
        body = np.array([1 + up[2], -up[1], up[0], 0.0])
        body /= np.linalg.norm(body)
        rolled = state[:2] / radius
        angle = max(np.linalg.norm(rolled), 1e-12)
        axis = np.array([-rolled[1], rolled[0], 0.0]) / angle
        ball = np.array([np.cos(angle / 2), *np.sin(angle / 2) * axis])
        body_spin = np.cross(up, change)
        ball_spin = np.array([-state[5], state[4], 0.0]) / radius
        data.qpos[:3] = *state[:2], radius
        data.qpos[3:7] = body
        data.qpos[7:11] = _times(_back(body), ball)
        data.qvel[:3] = *state[4:6], 0
        data.qvel[3:6] = _matrix(body).T @ body_spin
        data.qvel[6:9] = _matrix(ball).T @ (ball_spin - body_spin)

    def apply(self, data, inputs):
        """The motors turn with the body, so the wanted torque is first put in the body's axes."""
        turn = _matrix(data.qpos[3:7])
        on = turn[2, 2] > np.cos(CUTOFF)
        data.ctrl[:] = turn.T @ [-inputs[1], inputs[0], 0.0] * on

    def torques(self, data):
        """The inputs that are being applied."""
        x, y, _ = _matrix(data.qpos[3:7]) @ data.ctrl
        return np.array([y, -x])

    def start_states(self, task, count, rng):
        most = np.array([0.5, 0.5, *np.radians([10, 10]), 0.4, 0.4, *np.radians([20, 20])])
        return rng.uniform(-1, 1, (8, count)) * most[:, None]

    def xml(self):
        p = self.params
        r, i = p.ball_radius, p.body_mass * self.BODY_SPREAD**2
        dots = "".join(
            f'<geom class="look" type="sphere" size="{0.13 * r:.4f}" rgba="0.93 0.95 0.98 1" pos="{_xyz(0.91 * r * d)}"/>'
            for d in _corners()
        )
        return f"""<mujoco model="ballbot">
  <compiler angle="radian"/>
  <option timestep="0.001" integrator="RK4" cone="elliptic" impratio="100" gravity="0 0 {-p.gravity}"/>
  <visual>
    <global offwidth="960" offheight="540"/>
    <headlight ambient="0.4 0.4 0.4" diffuse="0.45 0.45 0.45"/>
  </visual>
  <asset>
    <texture name="sky" type="skybox" builtin="flat" rgb1="0.95 0.95 0.94" rgb2="0.95 0.95 0.94" width="32" height="192"/>
    <texture name="tiles" type="2d" builtin="checker" rgb1="0.88 0.88 0.87" rgb2="0.82 0.82 0.81" width="128" height="128"/>
    <material name="tiles" texture="tiles" texuniform="true" texrepeat="2 2"/>
  </asset>
  <default>
    <default class="look"><geom contype="0" conaffinity="0" mass="0"/></default>
    <default class="touch"><geom contype="2" conaffinity="1" friction="0.5"/></default>
  </default>
  <worldbody>
    <light pos="-1 -2 4" dir="0.25 0.45 -1" diffuse="0.5 0.5 0.5"/>
    <camera name="side" pos="0.9 -2.2 1.1" xyaxes="2.2 0.9 0 -0.612 1.496 5.65" fovy="35"/>
    <geom name="floor" type="plane" size="6 6 0.1" material="tiles" contype="1" conaffinity="2" condim="4"/>
    <body name="body" pos="0 0 {r}">
      <freejoint name="float"/>
      <inertial pos="0 0 {p.com_height}" mass="{p.body_mass}" diaginertia="{i:.6f} {i:.6f} {0.15 * i:.6f}"/>
      {_machine(r)}
      <body name="ball">
        <joint name="drive" type="ball" damping="{p.ball_friction}"/>
        <geom name="ball" type="sphere" size="{r}" mass="{p.ball_mass}" shellinertia="true" rgba="0.122 0.435 0.816 1"
              contype="2" conaffinity="1" condim="4" friction="1 0.01 0" solref="0.004 1" solimp="0.99 0.999 0.0005"/>
        {dots}
      </body>
    </body>
  </worldbody>
  <actuator>
    <motor name="torque_x" jointinparent="drive" gear="1 0 0"/>
    <motor name="torque_y" jointinparent="drive" gear="0 1 0"/>
    <motor name="torque_z" jointinparent="drive" gear="0 0 1"/>
  </actuator>
</mujoco>"""


def _xyz(vector):
    return " ".join(f"{v:.4f}" for v in vector)


def _corners():
    """Directions of the dots on the ball, which show it rolling: 6 faces and 8 corners."""
    faces = np.vstack([np.eye(3), -np.eye(3)])
    corners = np.array([[a, b, c] for a in (1, -1) for b in (1, -1) for c in (1, -1)])
    return [*faces, *(corners / np.sqrt(3))]


def _machine(r):
    """What the body looks like. Its weight is set apart from this, by its inertial."""
    orange, purple, teal = "0.851 0.329 0.118 1", "0.541 0.310 0.769 1", "0 0.502 0.416 1"
    dark, light = "0.2 0.21 0.23 1", "0.75 0.76 0.78 1"
    parts = []

    def rod(kind, start, end, size, colour, name="", touch=False):
        parts.append(
            f'<geom {f"name={chr(34)}{name}{chr(34)}" if name else ""} class="{"touch" if touch else "look"}" type="{kind}" '
            f'fromto="{_xyz(start)} {_xyz(end)}" size="{size}" rgba="{colour}"/>'
        )

    up = np.array([0, 0, 1.0])
    for k, turn in enumerate(WHEEL_TURNS):
        side = np.array([np.cos(turn), np.sin(turn), 0])
        touch = np.sin(WHEEL_ANGLE) * side + np.cos(WHEEL_ANGLE) * up
        axle = -np.cos(WHEEL_ANGLE) * side + np.sin(WHEEL_ANGLE) * up
        hub = (r + WHEEL_RADIUS) * touch
        rod("cylinder", hub - 0.012 * axle, hub + 0.012 * axle, WHEEL_RADIUS, teal, f"wheel_{k + 1}")
        rod("cylinder", hub - 0.014 * axle, hub + 0.014 * axle, 0.03, dark)
        rod("cylinder", hub + 0.014 * axle, hub + 0.08 * axle, 0.02, light)  # its motor
    for height in (0.2, 0.36, 0.52):
        rod("cylinder", height * up, (height + 0.012) * up, 0.14, dark, touch=True)
    for turn in WHEEL_TURNS + np.pi / 3:
        post = 0.12 * np.array([np.cos(turn), np.sin(turn), 0])
        rod("capsule", post + 0.2 * up, post + 0.53 * up, 0.008, light)
    rod("cylinder", 0.212 * up, 0.30 * up, 0.075, dark)  # battery
    rod("cylinder", 0.372 * up, 0.50 * up, 0.085, orange, "torso")
    rod("cylinder", 0.532 * up, 0.555 * up, 0.075, purple, "collar")
    rod("capsule", 0.55 * up, 0.62 * up, 0.02, light)
    parts.append(f'<geom name="head" class="touch" type="ellipsoid" pos="0 0 0.68" size="0.085 0.075 0.065" rgba="{light}"/>')
    for side in (-0.03, 0.03):
        parts.append(f'<geom class="look" type="sphere" pos="{side} -0.066 0.69" size="0.013" rgba="{dark}"/>')
    return "\n      ".join(parts)


# Quaternions (w, x, y, z).


def _times(a, b):
    w, v = a[0] * b[0] - a[1:] @ b[1:], a[0] * b[1:] + b[0] * a[1:] + np.cross(a[1:], b[1:])
    return np.array([w, *v])


def _back(q):
    return q * [1, -1, -1, -1]


def _matrix(q):
    w, x, y, z = q.tolist()
    return np.array([
        [1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
        [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
        [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)],
    ])  # fmt: skip


@dataclass(frozen=True)
class Gains:
    lean_p: float = 25.0  # N m of torque per rad of lean
    lean_d: float = 5.0  # N m per rad/s
    position_p: float = 0.10  # rad of lean asked for, per m
    position_i: float = 0.03  # rad per m s
    position_d: float = 0.20  # rad per m/s


class Pid(Law):
    """The two loops of cart pendulum lesson 2, once for x and once for y."""

    MOST_LEAN = np.radians(8)  # the most lean that the position loop may ask for

    def __init__(self, plant, gains=Gains()):
        self.plant, self.gains = plant, gains
        self.reset()

    def reset(self):
        self._total = np.zeros(2)

    def push(self, state, goal):
        g, error = self.gains, state - goal
        total = self._total + error[:2] * self.plant.period
        wanted = -(g.position_p * error[:2] + g.position_i * total + g.position_d * error[4:6])
        torque = g.lean_p * (error[2:4] - np.clip(wanted, -self.MOST_LEAN, self.MOST_LEAN))
        torque = torque + g.lean_d * error[6:8]
        # Stop adding up on an axis that is at a limit, so that the total does not wind up.
        free = (np.abs(wanted) < self.MOST_LEAN) & (np.abs(torque) < self.plant.limits)
        self._total = np.where(free, total, self._total)
        return torque


def follow(plant, name="move"):
    """Rolls 1 m along a saved plan and stops there."""
    motion = planning.load(RESULTS / f"{name}_plan.csv", plant)[:3]
    near = [0.05, 0.05, *np.radians([1, 1]), 0.05, 0.05, *np.radians([3, 3])]
    lost = {0: 0.5, 1: 0.5, 2: np.radians(20), 3: np.radians(20)}
    return planning.Follow(plant, motion, Lqr(plant), Lqr(plant), near, lost)
