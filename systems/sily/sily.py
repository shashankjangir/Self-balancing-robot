"""SILy, a rough model: the small robot's equations with guessed sizes, weights and motors.

EVERY NUMBER IN THIS FILE IS A GUESS. No part has been chosen or weighed. The one figure from a shop
is the 2.96 kg that Robokits lists for a 10 inch hub motor with its tyre.

Left out: suspension, a moving head, soft tyres, bumps, heat and a battery that runs down. The
centre of mass is assumed to sit exactly above the axle when SILy stands upright.

    python systems/sily/sily.py      prints what the guesses add up to
"""

import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np

sys.path.append(str(Path(__file__).parents[1] / "two_wheel_robot"))
import two_wheel_robot as small  # noqa: E402


@dataclass(frozen=True)
class Guess:
    """One group of parts. Weights in kg. Height is of its middle above the axle, in m."""

    part: str
    low: float
    middle: float
    high: float
    height: float
    size: tuple[float, float, float]  # m: length, width, height of a block that would hold it


WHEEL = Guess("Wheel: tyre and hub motor", 2.6, 3.0, 4.0, 0, (0.25, 0.08, 0.25))
BODY = (
    Guess("Frame and mounts", 0.8, 1.2, 2.0, 0.03, (0.16, 0.20, 0.15)),
    Guess("Suspension, both sides", 0.6, 1.0, 1.6, 0.04, (0.08, 0.26, 0.10)),
    Guess("Battery pack", 1.5, 2.2, 3.0, 0.03, (0.08, 0.16, 0.10)),
    Guess("Motor controllers", 0.2, 0.35, 0.6, 0.06, (0.10, 0.14, 0.03)),
    Guess("Computers, power boards and wiring", 0.4, 0.6, 1.0, 0.09, (0.12, 0.16, 0.05)),
    Guess("Armour and handle", 0.5, 0.9, 1.5, 0.09, (0.22, 0.24, 0.20)),
    Guess("Kickstand and actuator", 0.2, 0.4, 0.7, -0.04, (0.12, 0.10, 0.04)),
    Guess("Pan and tilt neck", 0.2, 0.35, 0.6, 0.13, (0.07, 0.07, 0.06)),
    Guess("Depth camera, LiDAR and other sensors", 0.25, 0.4, 0.7, 0.15, (0.12, 0.16, 0.06)),
    Guess("Head: helmet, screens and speaker", 0.4, 0.7, 1.1, 0.205, (0.18, 0.26, 0.13)),
)
LEVELS = {"Light guess": "low", "Middle guess": "middle", "Heavy guess": "high"}


def add_up(level="middle"):
    """The numbers the simulation needs, from the table."""
    weights = np.array([getattr(g, level) for g in BODY])
    heights = np.array([g.height for g in BODY])
    total = weights.sum()
    return {
        "body_mass": round(float(total), 2),
        "com_height": round(float(weights @ heights / total), 3),
        "wheel_mass": getattr(WHEEL, level),
    }


def _spread():
    """The body's inertia for each kg, about its centre of mass (roll, pitch, yaw)."""
    weights = np.array([g.middle for g in BODY])
    off = np.array([g.height for g in BODY]) - weights @ [g.height for g in BODY] / weights.sum()
    x, y, z = np.array([g.size for g in BODY]).T ** 2 / 12
    each = np.array([y + z + off**2, x + z + off**2, x + y])
    return each @ weights / weights.sum()


MIDDLE = add_up()
SPREAD = _spread()


@dataclass(frozen=True)
class Params(small.Params):
    radius: float = 0.125  # m. The planned 250 mm tyre, not yet measured under load.
    track: float = 0.34  # m between the wheels
    body_mass: float = MIDDLE["body_mass"]
    com_height: float = MIDDLE["com_height"]
    wheel_mass: float = MIDDLE["wheel_mass"]
    gear: float = 1.0  # a hub motor turns the wheel directly
    rotor_inertia: float = 0.0  # its rotor is already part of the wheel
    battery: float = 36.0  # V
    grip: float = 0.8
    peak_torque: float = 12.0  # N m for each wheel, standing still
    free_rpm: float = 550.0  # with nothing to push

    @property
    def body_inertia(self):
        return tuple(self.body_mass * SPREAD)

    @property
    def torque_per_volt(self):
        # Of the full 36 V pack, so that an emptier one is weaker.
        return self.peak_torque / Params.battery

    @property
    def torque_per_speed(self):
        return self.peak_torque / (self.free_rpm * 2 * np.pi / 60)

    @property
    def total_mass(self):
        return self.body_mass + 2 * self.wheel_mass


class Sily(small.TwoWheelRobot):
    Params = Params
    tolerances = np.array([0.1, np.radians(5), np.radians(30), np.inf, np.inf, np.inf])
    input_tolerances = np.array([12.0, 12.0])
    state_limits = {1: np.radians(20), 3: 1.5}
    unknown_push = np.array([3.0, 2.0])
    tasks = {}  # nothing to train: a policy learned on guesses would be thrown away
    fail_at = {0: 4.0, 1: np.radians(35)}

    def __init__(self, params=None):
        super().__init__(params)
        self.limits = np.array([self.params.battery, 10.0])

    def xml(self):
        p = self.params
        ix, iy, iz = p.body_inertia
        teal, copper, dark, ice = "0.03 0.36 0.39 1", "0.85 0.42 0.2 1", "0.13 0.15 0.18 1", "0.48 0.96 1 1"
        both = "".join(
            f"""
      <geom name="eye_{side}" class="drawn" type="ellipsoid" size="0.008 0.017 0.022" pos="0.091 {y * 0.042} 0.205" rgba="{ice}"/>
      <geom name="ear_{side}" class="drawn" type="box" size="0.012 0.013 0.028" pos="0 {y * 0.088} 0.262" euler="{-20 * y} 0 0" rgba="{copper}"/>
      <geom name="strip_{side}" class="drawn" type="capsule" size="0.007" fromto="0.083 0 0.05 0.083 {y * 0.085} 0.105" rgba="{copper}"/>
      <geom name="rail_{side}" class="drawn" type="capsule" size="0.009" fromto="-0.07 {y * 0.115} 0.09 -0.115 {y * 0.115} 0.235" rgba="{dark}"/>
      <body name="{side}_wheel" pos="0 {y * p.track / 2} 0">
        <joint name="{side}_wheel" axis="0 1 0" armature="{p.armature}" frictionloss="{p.dry_friction}"/>
        <inertial pos="0 0 0" mass="{p.wheel_mass}" diaginertia="{p.wheel_inertia[1]} {p.wheel_inertia[0]} {p.wheel_inertia[1]}"/>
        <geom name="{side}_contact" type="ellipsoid" size="{p.radius} {p.radius} 0.038" zaxis="0 1 0" rgba="0 0 0 0"/>
        <geom name="{side}_tyre" class="drawn" type="cylinder" size="{p.radius} 0.038" zaxis="0 1 0" rgba="{dark}"/>
        <geom name="{side}_rim" class="drawn" type="cylinder" size="0.078 0.040" zaxis="0 1 0" rgba="{copper}"/>
        <geom name="{side}_cap" class="drawn" type="cylinder" size="0.070 0.042" zaxis="0 1 0" rgba="{teal}"/>
        <geom name="{side}_spoke" class="drawn" type="box" size="0.056 0.0435 0.007" rgba="{copper}"/>
      </body>"""
            for side, y in (("left", 1), ("right", -1))
        )
        return f"""
<mujoco model="sily">
  <option timestep="0.001" integrator="implicitfast" cone="elliptic" impratio="20" gravity="0 0 {-small.G}"/>
  <default>
    <geom friction="{p.grip} 0.002 0.0001" solref="0.004 1" solimp="0.95 0.99 0.0005"/>
    <default class="drawn"><geom contype="0" conaffinity="0" mass="0"/></default>
  </default>
  <worldbody>
    <geom name="floor" type="plane" size="10 10 0.1"/>
    <body name="body" pos="0 0 {p.radius}">
      <freejoint name="body"/>
      <inertial pos="0 0 {p.com_height}" mass="{p.body_mass}" diaginertia="{ix} {iy} {iz}"/>
      <site name="imu" pos="0 0 0.03"/>
      <geom name="chassis" type="box" size="0.08 0.1 0.085" pos="0 0 0.03" rgba="{teal}"/>
      <geom name="axle" class="drawn" type="cylinder" size="0.025 {p.track / 2 - 0.04}" zaxis="0 1 0" rgba="{dark}"/>
      <geom name="neck" class="drawn" type="cylinder" size="0.032 0.018" pos="0 0 0.131" rgba="{dark}"/>
      <geom name="helmet" type="ellipsoid" size="0.09 0.13 0.063" pos="0 0 0.205" rgba="{teal}"/>
      <geom name="visor" class="drawn" type="ellipsoid" size="0.05 0.112 0.046" pos="0.046 0 0.205" rgba="0.02 0.04 0.06 1"/>
      <geom name="handle" class="drawn" type="cylinder" size="0.009 0.12" pos="-0.115 0 0.235" zaxis="0 1 0" rgba="{dark}"/>{both}
    </body>
  </worldbody>
  <actuator>
    {self._motor("left")}
    {self._motor("right")}
  </actuator>
  <sensor><accelerometer name="accelerometer" site="imu"/></sensor>
</mujoco>"""

    def start_states(self, task, count, rng):
        raise NotImplementedError("SILy is not trained while its weights are guesses.")


def steepest_slope(params, lean=30):
    """The steepest slope, in degrees, that it can stand on while leaning this far uphill.

    Strong motors do not help. The torque that holds the wheels on the slope also turns the body
    backwards, and only the weight of the leaning body can balance that:
        total mass * sin(slope) * wheel radius = body mass * height of its centre * sin(lean)
    """
    holds = params.body_mass * params.com_height * np.sin(np.radians(lean))
    return float(np.degrees(np.arcsin(min(1, holds / (params.total_mass * params.radius)))))


def centre_needed(params, slope=30, lean=30):
    """How high above the axle the body's centre must be to stand on this slope, in m."""
    ratio = np.sin(np.radians(slope)) / np.sin(np.radians(lean))
    return params.total_mass * params.radius * ratio / params.body_mass


def largest_lean(world):
    """The largest start lean, in steps of 5°, that LQR brings back with noisy sensors.

    LQR and its Kalman filter expect the middle guess. Without that filter SILy falls: its own
    acceleration fools the accelerometer.
    """
    from control import Controller, KalmanFilter, Lqr
    from plant import simulate

    caught, sily = 0, Sily()
    for degrees in range(5, 65, 5):
        start = [0, np.radians(degrees), 0, 0, 0, 0]
        controller = Controller(sily, Lqr(sily), KalmanFilter(sily))
        _, states, _ = simulate(sily, controller, start, 4, noise=1, world=world)
        if np.abs(states[-500:, 1]).max() > np.radians(2):
            break
        caught = degrees
    return caught


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    print("GUESSES ONLY. Nothing has been chosen or weighed.\n")
    print("              total   body's centre   largest lean   steepest slope    centre needed")
    print("               kg     above axle, m   caught, °      leaning 30°, °    for 30° slope, m")
    for name, level in LEVELS.items():
        p = Params(**add_up(level))
        lean = largest_lean(Sily(p))
        lean = "60 or more" if lean == 60 else lean
        print(f"{name:13} {p.total_mass:5.1f}   {p.com_height:11.3f}   {lean:>12}   "
              f"{steepest_slope(p):12.1f}   {centre_needed(p):17.3f}")
