"""The two-wheel robot: equations, MuJoCo model, sensors, PID and the planned move.

State: [distance rolled, pitch, yaw, speed, pitch rate, yaw rate].
Pitch 0 is upright and positive leans forwards. Positive yaw turns left, seen from above.
Inputs: [forward volts, turn volts]. Left motor = forward - turn, right motor = forward + turn.
"""

import sys
from dataclasses import dataclass
from pathlib import Path

import mujoco
import numpy as np

sys.path.append(str(Path(__file__).parents[2] / "common"))
import planning  # noqa: E402
from control import Law, Lqr  # noqa: E402
from plant import Plant  # noqa: E402

RESULTS = Path(__file__).with_name("results")
PLAN = RESULTS / "move_plan.csv"

G = 9.81  # m/s^2
RADIUS = 0.035  # m, of a wheel
TRACK = 0.16  # m between the wheels
IMU_HEIGHT = 0.03  # m above the axle

# Pololu #4865 at the gearbox output. The straight line from stall to no load is the whole model.
RATED_VOLTS = 12.0
STALL_TORQUE = 6.4 * 9.80665 / 100  # N m at 12 V
FREE_SPEED = 170 * 2 * np.pi / 60  # rad/s at 12 V
GEAR = 46.85  # 2249 counts per turn / 48 counts per motor turn
ROTOR_INERTIA = 5e-7  # kg m^2. An assumption: the maker does not publish it.


@dataclass(frozen=True)
class Params:
    radius: float = RADIUS  # m, of a wheel
    track: float = TRACK  # m between the wheels
    body_mass: float = 0.9  # kg, everything except the wheels
    com_height: float = 0.08  # m, the body's centre of mass above the axle
    wheel_mass: float = 0.05  # kg each
    gear: float = GEAR  # another gearbox on the same motor
    rotor_inertia: float = ROTOR_INERTIA  # kg m^2, before the gearbox
    battery: float = 7.4  # V, the most a motor can get
    dry_friction: float = 0.0  # N m in each gearbox. The equations leave it out.
    grip: float = 1.0  # friction coefficient of the tyres
    # Sensor errors besides random noise.
    motion_error: float = 1.0  # how much the robot's own acceleration fools the accelerometer
    accel_bias: float = 0.0  # degrees
    gyro_bias: float = 0.0  # degrees/s

    @property
    def body_inertia(self):
        """About the centre of mass (roll, pitch, yaw), like a block of 7 x 12 x 16 cm."""
        x, y, z = 0.07**2, 0.12**2, 0.16**2
        return tuple(self.body_mass / 12 * s for s in (y + z, x + z, x + y))

    @property
    def wheel_inertia(self):
        """Of one wheel (about its axle, across it), like a solid disc."""
        return self.wheel_mass * self.radius**2 / 2, self.wheel_mass * self.radius**2 / 4

    @property
    def torque_per_volt(self):
        return STALL_TORQUE / RATED_VOLTS * self.gear / GEAR

    @property
    def torque_per_speed(self):
        """Back EMF: the torque lost for each rad/s of the wheel relative to the body."""
        return STALL_TORQUE / FREE_SPEED * (self.gear / GEAR) ** 2

    @property
    def armature(self):
        """A geared rotor resists as if it were gear^2 times as heavy."""
        return self.rotor_inertia * self.gear**2


class TwoWheelRobot(Plant):
    Params = Params
    states = ("distance_m", "pitch_rad", "yaw_rad", "speed_m_s", "pitch_rate_rad_s", "yaw_rate_rad_s")
    angles = (1, 2)

    # Distance and yaw from the encoders, pitch from the accelerometer, pitch rate from the gyro.
    # The last one is the raw encoder reading, which turns with the body too. The shared filters
    # ignore it (a row of zeros); the complementary filter and the C++ controller use it.
    seen = np.array(
        [[1, 0, 0, 0, 0, 0], [0, 0, 1, 0, 0, 0], [0, 1, 0, 0, 0, 0], [0, 0, 0, 0, 1, 0], [0] * 6],
        dtype=float,
    )
    noise = np.array([0.0005, np.radians(0.25), np.radians(2), np.radians(0.3), 0.0005])
    rates = {3: 0, 5: 1}

    tolerances = np.array([0.1, np.radians(5), np.radians(30), np.inf, np.inf, np.inf])
    input_tolerances = np.array([3.0, 3.0])
    state_limits = {1: np.radians(20), 3: 0.25}  # m/s. The motors stop pushing at 0.38.
    unknown_push = np.array([1.0, 0.5])

    tasks = {"balance": "Start with a lean, stay upright and roll back to the start"}
    fail_at = {0: 1.5, 1: np.radians(35)}

    def __init__(self, params=None):
        super().__init__(params)
        self.limits = np.array([self.params.battery, 2.0])

    def derivatives(self, state, inputs):
        p = self.params
        _, pitch, _, speed, pitch_rate, yaw_rate = state
        forward, turn = inputs
        left = np.clip(forward - turn, -p.battery, p.battery)
        right = np.clip(forward + turn, -p.battery, p.battery)
        half = p.track / 2

        # Both motors together. Back EMF depends on how fast the wheels turn relative to the body.
        k, e, rotors = p.torque_per_volt, p.torque_per_speed, 2 * p.armature
        torque = k * (left + right) - 2 * e * (speed / p.radius - pitch_rate)
        spin, across = p.wheel_inertia
        ml = p.body_mass * p.com_height

        # The two planar equations, as mass matrix @ accelerations = forces.
        rolling = p.body_mass + 2 * p.wheel_mass + (2 * spin + rotors) / p.radius**2
        coupling = ml * np.cos(pitch) - rotors / p.radius
        tipping = p.body_inertia[1] + ml * p.com_height + rotors
        on_wheels = torque / p.radius + ml * np.sin(pitch) * pitch_rate**2
        on_body = ml * G * np.sin(pitch) - torque
        determinant = rolling * tipping - coupling**2
        speed_dot = (tipping * on_wheels - coupling * on_body) / determinant
        pitch_dot2 = (rolling * on_body - coupling * on_wheels) / determinant

        # Turning, as if the body were upright.
        turning = p.body_inertia[2] + 2 * (across + p.wheel_mass * half**2)
        turning += 2 * (spin + p.armature) * (half / p.radius) ** 2
        twist = (k * (right - left) - 2 * e * yaw_rate * half / p.radius) * half / p.radius
        return np.stack([speed, pitch_rate, yaw_rate, speed_dot, pitch_dot2, twist / turning])

    def xml(self):
        p = self.params
        ix, iy, iz = p.body_inertia
        spin, across = p.wheel_inertia
        half, h = p.track / 2, p.com_height
        # Drawn parts have no mass and touch nothing. `floor` parts below do the touching.
        dark, plate, copper = "0.16 0.18 0.21 1", "0.12 0.44 0.82 1", "0.85 0.33 0.12 1"
        posts = "".join(
            f'<geom name="post_{i}" class="drawn" type="cylinder" size="0.003 0.064" '
            f'pos="{x} {y} 0.079" rgba="0.75 0.77 0.8 1"/>'
            for i, (x, y) in enumerate([(-0.026, -0.05), (-0.026, 0.05), (0.026, -0.05), (0.026, 0.05)])
        )
        wheels = "".join(
            f"""
      <body name="{side}_wheel" pos="0 {y} 0">
        <joint name="{side}_wheel" axis="0 1 0" armature="{p.armature}" frictionloss="{p.dry_friction}"/>
        <inertial pos="0 0 0" mass="{p.wheel_mass}" diaginertia="{across} {spin} {across}"/>
        <geom name="{side}_contact" type="ellipsoid" size="{p.radius} {p.radius} 0.012" zaxis="0 1 0" rgba="0 0 0 0"/>
        <geom name="{side}_tyre" class="drawn" type="cylinder" size="{p.radius} 0.012" zaxis="0 1 0" rgba="{dark}"/>
        <geom name="{side}_hub" class="drawn" type="cylinder" size="0.022 0.0128" zaxis="0 1 0" rgba="0.9 0.91 0.93 1"/>
        <geom name="{side}_spoke" class="drawn" type="box" size="0.0205 0.0134 0.003" rgba="{copper}"/>
        <geom name="{side}_spoke_2" class="drawn" type="box" size="0.003 0.0134 0.0205" rgba="{copper}"/>
      </body>"""
            for side, y in (("left", half), ("right", -half))
        )
        return f"""
<mujoco model="two_wheel_robot">
  <option timestep="0.001" integrator="implicitfast" cone="elliptic" impratio="20" gravity="0 0 {-G}"/>
  <visual>
    <global offwidth="960" offheight="540"/>
    <headlight ambient="0.45 0.45 0.45" diffuse="0.45 0.45 0.45" specular="0 0 0"/>
  </visual>
  <default>
    <geom friction="{p.grip} 0.002 0.0001" solref="0.004 1" solimp="0.95 0.99 0.0005"/>
    <default class="drawn"><geom contype="0" conaffinity="0" mass="0"/></default>
  </default>
  <asset>
    <texture type="skybox" builtin="flat" rgb1="0.96 0.97 0.98" rgb2="0.96 0.97 0.98" width="32" height="32"/>
    <texture name="tiles" type="2d" builtin="checker" rgb1="0.88 0.9 0.92" rgb2="0.8 0.83 0.86" width="128" height="128"/>
    <material name="tiles" texture="tiles" texrepeat="5 5" texuniform="true"/>
  </asset>
  <worldbody>
    <light pos="-0.5 -1 2" dir="0.2 0.4 -1" directional="true" diffuse="0.5 0.5 0.5"/>
    <geom name="floor" type="plane" size="10 10 0.1" material="tiles"/>
    <body name="body" pos="0 0 {p.radius}">
      <freejoint name="body"/>
      <camera name="side" mode="track" pos="0.25 -0.75 0.2" xyaxes="0.95 0.316 0 -0.06 0.18 0.98" fovy="28"/>
      <inertial pos="0 0 {h}" mass="{p.body_mass}" diaginertia="{ix} {iy} {iz}"/>
      <site name="imu" pos="0 0 {IMU_HEIGHT}"/>
      <geom name="shell" type="box" size="0.034 0.058 0.066" pos="0 0 0.08" rgba="0 0 0 0"/>
      <geom name="plate_low" class="drawn" type="box" size="0.034 0.058 0.002" pos="0 0 0.016" rgba="{plate}"/>
      <geom name="plate_middle" class="drawn" type="box" size="0.034 0.058 0.002" pos="0 0 0.08" rgba="{plate}"/>
      <geom name="plate_top" class="drawn" type="box" size="0.034 0.058 0.002" pos="0 0 0.144" rgba="{plate}"/>
      <geom name="motor_left" class="drawn" type="cylinder" size="0.0125 0.026" pos="0 0.036 0" zaxis="0 1 0" rgba="0.62 0.64 0.67 1"/>
      <geom name="motor_right" class="drawn" type="cylinder" size="0.0125 0.026" pos="0 -0.036 0" zaxis="0 1 0" rgba="0.62 0.64 0.67 1"/>
      <geom name="board" class="drawn" type="box" size="0.026 0.045 0.0015" pos="0 0 0.05" rgba="0 0.5 0.41 1"/>
      <geom name="chip" class="drawn" type="box" size="0.009 0.013 0.002" pos="0 0.01 0.0535" rgba="{dark}"/>
      <geom name="battery" class="drawn" type="box" size="0.018 0.046 0.014" pos="0 0 0.097" rgba="{copper}"/>
      <geom name="light" class="drawn" type="sphere" size="0.005" pos="0.03 0 0.148" rgba="0.1 0.75 0.4 1"/>
      {posts}{wheels}
    </body>
  </worldbody>
  <actuator>
    {self._motor("left")}
    {self._motor("right")}
  </actuator>
  <sensor><accelerometer name="accelerometer" site="imu"/></sensor>
</mujoco>"""

    def _motor(self, side):
        p = self.params
        return (
            f'<general name="{side}_motor" joint="{side}_wheel" ctrllimited="true" '
            f'ctrlrange="{-p.battery} {p.battery}" gaintype="fixed" gainprm="{p.torque_per_volt}" '
            f'biastype="affine" biasprm="0 0 {-p.torque_per_speed}"/>'
        )

    def apply(self, data, inputs):
        forward, turn = inputs
        data.ctrl[:] = forward - turn, forward + turn  # MuJoCo clips each to the battery

    def read(self, model, data):
        p = self.params
        # qpos: position (3), rotation (4), left and right wheel. qvel: the same with rotation (3).
        r = np.zeros(9)
        mujoco.mju_quat2Mat(r, data.qpos[3:7])
        pitch = np.arctan2(-r[6], r[8])
        yaw = np.arctan2(-r[1], r[4])  # which way the axle points
        turn_rate = r[6:] @ data.qvel[3:6]
        distance = p.radius * (data.qpos[7:].mean() + pitch)
        speed = p.radius * (data.qvel[6:].mean() + data.qvel[4])
        return np.array([distance, pitch, yaw, speed, data.qvel[4], turn_rate])

    def write(self, model, data, state):
        p = self.params
        distance, pitch, yaw, speed, pitch_rate, yaw_rate = state
        heading = np.array([np.cos(yaw), np.sin(yaw), 0])
        data.qpos[:3] = distance * heading + [0, 0, p.radius]
        turned = np.array([np.cos(yaw / 2), 0, 0, np.sin(yaw / 2)])
        leaned = np.array([np.cos(pitch / 2), 0, np.sin(pitch / 2), 0])
        mujoco.mju_mulQuat(data.qpos[3:7], turned, leaned)
        sides = np.array([-1, 1]) * p.track / 2 / p.radius
        data.qpos[7:] = distance / p.radius - pitch + sides * yaw
        data.qvel[:3] = speed * heading
        data.qvel[3:6] = -np.sin(pitch) * yaw_rate, pitch_rate, np.cos(pitch) * yaw_rate
        data.qvel[6:] = speed / p.radius - pitch_rate + sides * yaw_rate

    def measure(self, model, data):
        p = self.params
        state = self.read(model, data)
        encoder = p.radius * data.qpos[7:].mean()
        yaw = p.radius * (data.qpos[8] - data.qpos[7]) / p.track
        forwards, _, up = data.sensordata[:3]
        fooled = np.arctan2(-forwards, up) - state[1]
        fooled = (fooled + np.pi) % (2 * np.pi) - np.pi
        if data.time == 0:
            fooled = 0.0  # it is held still until it is let go
        pitch = state[1] + p.motion_error * fooled + np.radians(p.accel_bias)
        rate = state[4] + np.radians(p.gyro_bias)
        return np.array([state[0], yaw, pitch, rate, encoder])

    def start_states(self, task, count, rng):
        most = np.array([0.4, np.radians(12), np.radians(30), 0.15, 0.5, 0.5])
        return most[:, None] * rng.uniform(-1, 1, (6, count))


class Complementary:
    """The simple filter: turn with the gyro, and lean slowly towards the accelerometer."""

    SPEED_TIME = 0.03  # s, smoothing of the encoder speeds

    def __init__(self, plant, seconds=1.0):
        self.plant = plant
        self.seconds = seconds  # how slowly the accelerometer is believed
        self.reset()

    def reset(self):
        self.estimate = None

    def update(self, measured, _inputs):
        _, yaw, pitch, rate, encoder = measured
        if self.estimate is None:
            self.estimate = np.array([encoder + self.plant.params.radius * pitch, pitch, yaw, 0, rate, 0])
            return self.estimate
        last, dt = self.estimate, self.plant.period
        keep = self.seconds / (self.seconds + dt)
        turned = last[1] + rate * dt
        off = (pitch - turned + np.pi) % (2 * np.pi) - np.pi
        lean = turned + (1 - keep) * off
        distance = encoder + self.plant.params.radius * lean
        share = dt / (self.SPEED_TIME + dt)
        speed = last[3] + share * ((distance - last[0]) / dt - last[3])
        yaw_rate = last[5] + share * ((yaw - last[2]) / dt - last[5])
        self.estimate = np.array([distance, lean, yaw, speed, rate, yaw_rate])
        return self.estimate


@dataclass(frozen=True)
class Gains:
    # These also work with no rotor inertia and with twice the assumed one. The C++ has the same.
    pitch_p: float = 80.0  # V/rad
    pitch_d: float = 6.0  # V s/rad
    speed_p: float = 0.8  # rad per m/s
    speed_i: float = 0.4  # rad per m
    position_p: float = 0.6  # m/s per m
    yaw_p: float = 3.0  # V/rad
    yaw_d: float = 0.3  # V s/rad


class Pid(Law):
    """Position loop -> speed loop -> pitch loop, each faster than the one before."""

    SPEED_EVERY, POSITION_EVERY = 5, 25  # control steps: 50 and 10 times a second
    TOP_SPEED = 0.15  # m/s that the position loop may ask for. Above 0.2 it can fall: see lesson 2.
    TOP_LEAN = np.radians(8)  # that the speed loop may ask for

    def __init__(self, plant, gains=Gains()):
        self.plant, self.gains = plant, gains
        self.reset()

    def reset(self):
        self._count = 0
        self._wanted_speed = self._wanted_lean = self._sum = 0.0

    def push(self, state, goal):
        g = self.gains
        error = self.plant.wrap(goal - state)
        if self._count % self.POSITION_EVERY == 0:
            wanted = goal[3] + g.position_p * error[0]
            self._wanted_speed = np.clip(wanted, -self.TOP_SPEED, self.TOP_SPEED)
        if self._count % self.SPEED_EVERY == 0:
            off = self._wanted_speed - state[3]
            total = self._sum + g.speed_i * off * self.SPEED_EVERY * self.plant.period
            self._sum = np.clip(total, -self.TOP_LEAN, self.TOP_LEAN)
            self._wanted_lean = np.clip(g.speed_p * off + self._sum, -self.TOP_LEAN, self.TOP_LEAN)
        self._count += 1
        forward = g.pitch_p * (state[1] - self._wanted_lean) + g.pitch_d * state[4]
        return np.array([forward, g.yaw_p * error[2] - g.yaw_d * state[5]])


def planned_move(plant):
    """Roll 1 m along the saved plan, then stay there."""
    near = [0.03, np.radians(3), np.radians(5), 0.05, 0.2, 0.2]
    lost = {0: 0.3, 1: np.radians(20)}
    return planning.Follow(plant, planning.load(PLAN, plant), Pid(plant), Lqr(plant), near, lost)
