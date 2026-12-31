"""SILy's rough model on the dashboard. Every size, weight and motor figure is a guess."""

import sys
from dataclasses import asdict

from describe import Control, Drive, Preset, Reading, Steering
from plant_view import SYSTEMS_FOLDER, PlantView
from view_two_wheel_robot import View as SmallRobot

sys.path.append(str(SYSTEMS_FOLDER / "sily"))
from sily import BODY, LEVELS, WHEEL, Params, Sily, add_up  # noqa: E402


class View(SmallRobot):
    folder = "sily"
    plant_class = Sily
    view = {"centre": (0, 0, 0.21), "width": 1.1, "height": 0.6}
    grab_strength = 250.0
    can_navigate = False  # the course is made for the small robot
    steering = Steering("vehicle", places=(2, 0), speeds=(5, 3), most=(-1.5, 1.0), pick_up=(4.0, 0.4),
                        leash=(0.6, 0.5))  # fmt: skip
    drives = [
        Drive("forward", "Drive", -36, 36, 0.5, 0, "V", body="body", axis=(1, 0, 0),
              negative="Back", positive="Forward", keys=("ArrowDown", "ArrowUp")),
        Drive("turn", "Turn", -10, 10, 0.5, 0, "V", body="body", axis=(0, 0, -1),
              negative="Left", positive="Right", keys=("ArrowLeft", "ArrowRight")),
    ]  # fmt: skip
    start = [
        Control("pitch", "Lean forwards", -90, 90, 1, 5, "°"),
        Control("heading", "Heading", -180, 180, 5, 0, "°"),
        Control("speed", "Speed", -2, 2, 0.1, 0, "m/s"),
        Control("pitch_rate", "Lean speed", -180, 180, 5, 0, "°/s"),
    ]
    presets_name = "How heavy it might be"
    presets = [Preset(name, add_up(level)) for name, level in LEVELS.items()]
    params = [
        Control("body_mass", "Body mass (guess)", 3, 20, 0.01, Params.body_mass, "kg"),
        Control("wheel_mass", "Mass of each wheel (guess)", 1, 6, 0.1, Params.wheel_mass, "kg"),
        Control("com_height", "Body's centre above the axle (guess)", 0.01, 0.2, 0.001, Params.com_height, "m"),
        Control("peak_torque", "Peak torque of each motor (guess)", 2, 30, 0.5, Params.peak_torque, "N·m"),
        Control("free_rpm", "Free speed of each motor (guess)", 100, 900, 10, Params.free_rpm, "rpm"),
        Control("battery", "Battery", 24, 42, 0.5, Params.battery, "V"),
        Control("grip", "Tyre grip (guess)", 0.05, 1.5, 0.05, Params.grip, ""),
        Control("motion_error", "Accelerometer feels motion", 0, 1, 0.1, Params.motion_error, ""),
        Control("accel_bias", "Accelerometer bias", -5, 5, 0.5, Params.accel_bias, "°"),
        Control("gyro_bias", "Gyro bias", -3, 3, 0.1, Params.gyro_bias, "°/s"),
    ]
    sensors = [*PlantView.sensors, Control("imu_off", "IMU unplugged", 0, 1, 1, 0, "")]
    guesses = [{**asdict(g), "count": 2 if g is WHEEL else 1} for g in (WHEEL, *BODY)]
    readings = [
        Reading("pitch", "Lean", -90, 90, 1, "°", geom="helmet"),
        Reading("position", "Distance rolled", -4, 4, 2, "m", geom="left_rim"),
        Reading("heading", "Heading", -180, 180, 0, "°"),
        Reading("forward", "Forward volts", -36, 36, 1, "V"),
        Reading("turn", "Turn volts", -10, 10, 1, "V"),
    ]
    goals = [
        Control("position", "Go to", -3, 3, 0.05, 0, "m"),
        Control("heading", "Face", -180, 180, 5, 0, "°"),
    ]
    lqr_settings = [
        Control("tolerance_0", "Accepted distance error", 0.01, 1, 0.01, 0.1, "m"),
        Control("tolerance_1", "Accepted lean", 1, 20, 0.5, 5, "°"),
        Control("tolerance_2", "Accepted heading error", 5, 90, 5, 30, "°"),
        Control("input_tolerance", "Accepted volts", 2, 36, 1, 12, "V"),
    ]
    mpc_settings = [
        Control("limit_1", "Lean limit", 2, 30, 1, 20, "°"),
        Control("limit_3", "Speed limit", 0.2, 3, 0.1, 1.5, "m/s"),
        Control("input_limit", "Volt limit", 4, 36, 1, 36, "V"),
        Control("horizon", "Look-ahead", 0.02, 1, 0.02, 0.5, "s"),
    ]

    def own_controllers(self):
        return []  # the small robot's PID and C++ gains do not fit SILy
