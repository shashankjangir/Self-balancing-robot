"""A ball rolling on a plate that two servos tilt: the model, its PID and its planned move.

x and y are the ball's position on the plate, in metres from its middle. Tilt x lowers the +x side
of the plate, so a positive tilt x speeds the ball up towards +x. Tilt y does the same for y.
"""

import sys
from dataclasses import dataclass
from pathlib import Path

import mujoco
import numpy as np

sys.path.append(str(Path(__file__).parents[2] / "common"))
import planning  # noqa: E402
from control import Law, Lqr  # noqa: E402
from plant import TIMESTEP, Plant  # noqa: E402

PLAN = Path(__file__).with_name("results") / "move_plan.csv"

EDGE = 0.15  # m, from the middle of the plate to its edges
PIVOT = np.array([0, 0, 0.14])  # m, where the plate tilts about, above the bench
TOP = 0.008  # m, the top of the plate above the pivot
ARM = 0.11  # m, from the pivot to the rods that tilt the plate

# The servo behind each tilt: a stiff motor that follows a smoothed command.
INERTIA = 0.002  # kg m^2 that a servo turns: the plate, and the servo's own gears
STIFFNESS = 500.0  # rad/s, how fast it corrects an error
TORQUE = 2.0  # N m, the most it can give, like a strong hobby servo

# The goal of the tracking target: a circle about the middle, once round every 6 s.
CIRCLE_RADIUS, CIRCLE_PERIOD = 0.06, 6.0


@dataclass(frozen=True)
class Params:
    ball_mass: float = 0.26  # kg, solid steel
    ball_radius: float = 0.02  # m
    friction: float = 0.8  # between ball and plate
    servo_lag: float = 0.05  # s, time constant of the servos
    gravity: float = 9.81  # m/s^2


class BallAndPlate(Plant):
    Params = Params
    states = ("x_m", "y_m", "tilt_x_rad", "tilt_y_rad", "x_dot_m_s", "y_dot_m_s")
    limits = np.radians([12.0, 12.0])

    # A camera sees the ball and the servos report their angles.
    seen = np.eye(6)[:4]
    noise = np.array([0.001, 0.001, np.radians(0.2), np.radians(0.2)])
    rates = {4: 0, 5: 1}

    tolerances = np.array([0.02, 0.02, np.inf, np.inf, np.inf, np.inf])
    input_tolerances = np.radians([3.0, 3.0])
    state_limits = {0: 0.13, 1: 0.13}
    limit_price = 1.0  # a high price makes MPC slam the plate near a limit, which throws the ball
    unknown_push = np.radians([1.0, 1.0])
    unknown_change = np.array([0, 0, 0, 0, 0.02, 0.02])  # m/s: a hand, or a bench off level

    tasks = {"hold": "Bring the ball to the middle and keep it there"}
    fail_at = {0: EDGE, 1: EDGE}

    def derivatives(self, state, inputs):
        p = self.params
        _, _, tilt_x, tilt_y, vx, vy = state
        pull = 5 / 7 * p.gravity
        return np.stack([
            vx, vy,
            (inputs[0] - tilt_x) / p.servo_lag, (inputs[1] - tilt_y) / p.servo_lag,
            pull * np.sin(tilt_x), pull * np.cos(tilt_x) * np.sin(tilt_y),
        ])  # fmt: skip

    def start_states(self, task, count, rng):
        size = np.array([0.1, 0.1, 0.09, 0.09, 0.15, 0.15])
        return size[:, None] * rng.uniform(-1, 1, (6, count))

    # The first numbers in MuJoCo's qpos: tilt x, tilt y, the servo arms, the rods, then the ball.

    def read(self, model, data):
        turn = _turn(*data.qpos[:2])
        spot = data.qpos[6:9] - PIVOT
        # The speed as seen by somebody who tilts with the plate. Tilt y turns about the plate's -x.
        spin = np.array([0, data.qvel[0], 0]) - turn[:, 0] * data.qvel[1]
        speed = data.qvel[6:9] - np.cross(spin, spot)
        return np.concatenate([(spot @ turn)[:2], data.qpos[:2], (speed @ turn)[:2]])

    def fallen(self, data):
        """Whether the ball has left the plate."""
        x, y, height = (data.qpos[6:9] - PIVOT) @ _turn(*data.qpos[:2])
        return max(abs(x), abs(y)) > EDGE or height < TOP

    def write(self, model, data, state):
        x, y, tilt_x, tilt_y, vx, vy = state
        radius, turn = self.params.ball_radius, _turn(tilt_x, tilt_y)
        tilts = np.array([tilt_x, tilt_y])
        data.qpos[:6] = [*tilts, *tilts, *[-ARM, ARM] * np.sin(tilts)]
        data.act[:] = data.ctrl[:] = tilts
        data.qpos[6:9] = PIVOT + turn @ [x, y, TOP + radius]
        # Turned as if it had rolled here from the middle, so that it is seen to roll in videos.
        rolled = turn @ [-y, x, 0] / radius
        distance = np.linalg.norm(rolled)
        mujoco.mju_axisAngle2Quat(data.qpos[9:13], rolled / max(distance, 1e-9), distance)
        data.qvel[:] = 0
        data.qvel[6:9] = turn @ [vx, vy, 0]
        back = np.zeros(4)
        mujoco.mju_negQuat(back, data.qpos[9:13])
        mujoco.mju_rotVecQuat(data.qvel[9:12], turn @ [-vy, vx, 0] / radius, back)

    def xml(self):
        p, z = self.params, PIVOT[2]
        kp, kv = INERTIA * STIFFNESS**2, 2 * INERTIA * STIFFNESS
        smooth = max(p.servo_lag - 2 / STIFFNESS, 1e-3)  # the motor itself adds 2 / STIFFNESS
        servo = f'ctrlrange="{-self.limits[0]} {self.limits[0]}" forcerange="{-TORQUE} {TORQUE}" ' \
                f'kp="{kp}" kv="{kv}" timeconst="{smooth}"'  # fmt: skip
        gears = INERTIA - 0.2 * (2 * EDGE) ** 2 / 12
        return f"""
<mujoco model="ball_and_plate">
  <compiler angle="radian"/>
  <option timestep="{TIMESTEP}" integrator="implicitfast" cone="elliptic" impratio="10"
          gravity="0 0 {-p.gravity}"/>
  <visual>
    <global offwidth="960" offheight="540"/>
    <headlight ambient="0.5 0.5 0.5" diffuse="0.3 0.3 0.3" specular="0.1 0.1 0.1"/>
  </visual>
  <asset>
    <texture name="sky" type="skybox" builtin="flat" rgb1="0.95 0.95 0.94" rgb2="0.95 0.95 0.94" width="32" height="192"/>
  </asset>
  <default>
    <geom contype="0" conaffinity="0"/>
    <default class="solid"><geom conaffinity="1" condim="6" friction="0.6 0.005 0.0004"/></default>
    <default class="link"><joint armature="0.00002"/></default>
    <equality solref="0.004 1"/>
  </default>

  <worldbody>
    <light pos="0.3 -0.6 1.5" dir="-0.2 0.4 -1" diffuse="0.35 0.35 0.35" specular="0.1 0.1 0.1"/>
    <camera name="side" pos="0 -0.66 0.40" xyaxes="1 0 0 0 0.38 0.925" fovy="33"/>
    <geom name="bench" class="solid" type="plane" size="1 1 0.05" rgba="0.86 0.84 0.80 1"/>
    <geom name="base" class="solid" type="box" pos="0 0 0.005" size="0.07 0.07 0.005" rgba="0.30 0.32 0.35 1"/>
    <geom name="post" class="solid" type="cylinder" fromto="0 0 0.01 0 0 {z - 0.006}" size="0.009" rgba="0.55 0.57 0.60 1"/>
    <geom name="joint" type="sphere" pos="0 0 {z}" size="0.007" rgba="0.30 0.32 0.35 1"/>
    <geom name="servo_x" class="solid" type="box" pos="0 -0.03 0.04" size="0.020 0.012 0.030" rgba="0.16 0.17 0.19 1"/>
    <geom name="servo_y" class="solid" type="box" pos="-0.03 0 0.04" size="0.012 0.020 0.030" rgba="0.16 0.17 0.19 1"/>

    <body name="plate" pos="0 0 {z}">
      <joint name="tilt_x" axis="0 1 0" range="-0.3 0.3" limited="true" armature="{gears}"/>
      <joint name="tilt_y" axis="-1 0 0" range="-0.3 0.3" limited="true" armature="{gears}"/>
      <geom name="plate" type="box" pos="0 0 {TOP - 0.003}" size="{EDGE} {EDGE} 0.003" mass="0.2" rgba="0.80 0.84 0.88 1"/>
      <geom name="line_x" type="box" pos="0 0 {TOP}" size="{EDGE} 0.0012 0.0003" mass="0" rgba="0.122 0.435 0.816 1"/>
      <geom name="line_y" type="box" pos="0 0 {TOP}" size="0.0012 {EDGE} 0.0003" mass="0" rgba="0.750 0.220 0.450 1"/>
    </body>

    <!-- Each arm stays parallel to the plate, and its rod pulls the plate's edge up and down. -->
    <body name="arm_x" pos="0 0 0.058">
      <joint name="arm_x" class="link" axis="0 1 0"/>
      <geom name="arm_x" type="capsule" fromto="0 -0.012 0 {ARM} 0 0" size="0.005" mass="0.004" rgba="0.851 0.329 0.118 1"/>
    </body>
    <body name="arm_y" pos="0 0 0.058">
      <joint name="arm_y" class="link" axis="-1 0 0"/>
      <geom name="arm_y" type="capsule" fromto="-0.012 0 0 0 {-ARM} 0" size="0.005" mass="0.004" rgba="0.541 0.310 0.769 1"/>
    </body>
    <body name="rod_x" pos="{ARM} 0 0.058">
      <joint name="rod_x" class="link" type="slide" axis="0 0 1"/>
      <geom name="rod_x" type="capsule" fromto="0 0 0 0 0 {z - 0.058}" size="0.003" mass="0.004" rgba="0.851 0.329 0.118 1"/>
    </body>
    <body name="rod_y" pos="0 {-ARM} 0.058">
      <joint name="rod_y" class="link" type="slide" axis="0 0 1"/>
      <geom name="rod_y" type="capsule" fromto="0 0 0 0 0 {z - 0.058}" size="0.003" mass="0.004" rgba="0.541 0.310 0.769 1"/>
    </body>

    <body name="ball" pos="0 0 {z + TOP + p.ball_radius}">
      <freejoint name="ball"/>
      <geom name="ball" type="sphere" size="{p.ball_radius}" mass="{p.ball_mass}" contype="1" rgba="0.122 0.435 0.816 1"/>
      <geom name="ball_band" type="cylinder" size="{1.01 * p.ball_radius} {0.12 * p.ball_radius}" mass="0" rgba="0.96 0.96 0.96 1"/>
    </body>
  </worldbody>

  <contact>
    <pair geom1="ball" geom2="plate" condim="3" friction="{p.friction} {p.friction} 0.005 0.0001 0.0001" solref="0.004 1"/>
  </contact>
  <equality>
    <joint joint1="arm_x" joint2="tilt_x" polycoef="0 1 0 0 0"/>
    <joint joint1="arm_y" joint2="tilt_y" polycoef="0 1 0 0 0"/>
    <joint joint1="rod_x" joint2="tilt_x" polycoef="0 {-ARM} 0 {ARM / 6} 0"/>
    <joint joint1="rod_y" joint2="tilt_y" polycoef="0 {ARM} 0 {-ARM / 6} 0"/>
  </equality>
  <actuator>
    <position name="servo_x" joint="tilt_x" {servo}/>
    <position name="servo_y" joint="tilt_y" {servo}/>
  </actuator>
</mujoco>"""


def _turn(tilt_x, tilt_y):
    """Rotation matrix from the plate's own directions to the room's."""
    cx, sx, cy, sy = np.cos(tilt_x), np.sin(tilt_x), np.cos(tilt_y), np.sin(tilt_y)
    return np.array([[cx, -sx * sy, sx * cy], [0, cy, sy], [-sx, -cx * sy, cx * cy]])


def circle(radius=CIRCLE_RADIUS, period=CIRCLE_PERIOD, centre=(0.0, 0.0)):
    """A goal that goes round a circle: where the ball should be, and how fast it should move."""

    def goal(time):
        turn = 2 * np.pi / period
        c, s = radius * np.cos(turn * time), radius * np.sin(turn * time)
        return np.array([centre[0] + c, centre[1] + s, 0, 0, -turn * s, turn * c])

    return goal


@dataclass
class Gains:
    p: float = 3.0  # rad of tilt per m
    i: float = 0.5  # rad per m s
    d: float = 1.1  # rad per m/s


class Pid(Law):
    """Two separate PID loops: x sets one tilt, and y sets the other."""

    def __init__(self, plant, gains=None):
        self.plant, self.gains = plant, gains or Gains()
        self.reset()

    def reset(self):
        self._total = np.zeros(2)

    def push(self, state, goal):
        g = self.gains
        error, speed_error = (goal - state)[:2], (goal - state)[4:]
        wanted = g.p * error + g.i * self._total + g.d * speed_error
        # Do not add up errors while a servo is at its limit (windup).
        self._total += np.where(np.abs(wanted) < self.plant.limits, error, 0) * self.plant.period
        return wanted


class PlannedMove(planning.Follow):
    """Brings the ball to one corner, then takes it to the opposite corner along the saved plan."""

    def __init__(self, plant, motion=None):
        super().__init__(
            plant, motion or planning.load(PLAN, plant), Lqr(plant), Lqr(plant),
            near=[0.003, 0.003, 0.02, 0.02, 0.01, 0.01], lost={0: 0.05, 1: 0.05},
        )  # fmt: skip

    def push(self, state, goal):
        return super().push(state, np.zeros(6))  # the plan has its own start and end
