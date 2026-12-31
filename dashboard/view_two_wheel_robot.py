"""The two-wheel robot on the dashboard. Turning right is positive here, as on a steering wheel;
in the equations turning left is."""

import sys
from dataclasses import replace

import numpy as np
from describe import Control, Controller, Drive, Reading, Steering
from plant_view import SYSTEMS_FOLDER, PlantView

sys.path.append(str(SYSTEMS_FOLDER / "two_wheel_robot"))
from control import Mpc  # noqa: E402
from cpp_controller import CppController  # noqa: E402
from planning import Follow  # noqa: E402
from two_wheel_robot import Gains, Params, Pid, TwoWheelRobot, planned_move  # noqa: E402


class View(PlantView):
    folder = "two_wheel_robot"
    plant_class = TwoWheelRobot
    view = {"centre": (0, 0, 0.09), "width": 0.5, "height": 0.3}
    environment = "floor"
    follow = "body"
    grab = ("body",)
    pose_joints = ("body",)
    grab_strength = 20.0
    turns = True
    # Turning left is positive in the state, and right on the stick.
    steering = Steering("vehicle", places=(2, 0), speeds=(5, 3), most=(-1.2, 0.2), pick_up=(4.0, 0.25),
                        leash=(0.6, 0.2))  # fmt: skip

    drives = [
        Drive("forward", "Drive", -7.4, 7.4, 0.1, 0, "V", body="body", axis=(1, 0, 0),
              negative="Back", positive="Forward", keys=("ArrowDown", "ArrowUp")),
        Drive("turn", "Turn", -2, 2, 0.1, 0, "V", body="body", axis=(0, 0, -1),
              negative="Left", positive="Right", keys=("ArrowLeft", "ArrowRight")),
    ]  # fmt: skip
    start = [
        Control("pitch", "Lean forwards", -90, 90, 1, 5, "°"),
        Control("heading", "Heading", -180, 180, 5, 0, "°"),
        Control("speed", "Speed", -0.4, 0.4, 0.05, 0, "m/s"),
        Control("pitch_rate", "Lean speed", -180, 180, 5, 0, "°/s"),
    ]
    params = [
        Control("body_mass", "Body mass", 0.3, 2, 0.05, Params.body_mass, "kg"),
        Control("com_height", "Centre of mass above the axle", 0.02, 0.15, 0.005, Params.com_height, "m"),
        Control("battery", "Battery", 3, 7.4, 0.1, Params.battery, "V"),
        Control("gear", "Gear ratio (to 1)", 10, 75, 0.05, Params.gear, ""),
        Control("grip", "Tyre grip", 0.05, 1.5, 0.05, Params.grip, ""),
        Control("dry_friction", "Gearbox friction", 0, 0.05, 0.005, Params.dry_friction, "N·m"),
        Control("motion_error", "Accelerometer feels motion", 0, 1, 0.1, Params.motion_error, ""),
        Control("accel_bias", "Accelerometer bias", -5, 5, 0.5, Params.accel_bias, "°"),
        Control("gyro_bias", "Gyro bias", -3, 3, 0.1, Params.gyro_bias, "°/s"),
    ]
    sensors = [
        *PlantView.sensors,
        Control("imu_off", "IMU unplugged", 0, 1, 1, 0, ""),
    ]
    readings = [
        Reading("pitch", "Lean", -90, 90, 1, "°", geom="battery"),
        Reading("position", "Distance rolled", -2, 2, 3, "m", geom="plate_middle"),
        Reading("heading", "Heading", -180, 180, 0, "°"),
        Reading("forward", "Forward volts", -7.4, 7.4, 1, "V"),
        Reading("turn", "Turn volts", -2, 2, 1, "V"),
    ]
    goals = [
        Control("position", "Go to", -2, 2, 0.05, 0, "m"),
        Control("heading", "Face", -180, 180, 5, 0, "°"),
    ]
    lqr_settings = [
        Control("tolerance_0", "Accepted distance error", 0.02, 1, 0.01, 0.1, "m"),
        Control("tolerance_1", "Accepted lean", 1, 20, 0.5, 5, "°"),
        Control("tolerance_2", "Accepted heading error", 5, 90, 5, 30, "°"),
        Control("input_tolerance", "Accepted volts", 0.5, 7, 0.5, 3, "V"),
    ]
    mpc_settings = [
        Control("limit_1", "Lean limit", 2, 30, 1, 20, "°"),
        Control("limit_3", "Speed limit", 0.05, 0.4, 0.05, 0.25, "m/s"),
        Control("input_limit", "Volt limit", 1, 7.4, 0.2, 7.4, "V"),
        Control("horizon", "Look-ahead", 0.02, 1, 0.02, 0.5, "s"),
    ]

    def own_controllers(self):
        return [
            Controller("pid", "PID", "Three loops: distance sets a speed, speed sets a lean, and "
                       "lean sets the volts.", [
                Control("pitch_p", "Lean P", 0, 300, 5, Gains.pitch_p, "V/rad"),
                Control("pitch_d", "Lean D", 0, 40, 1, Gains.pitch_d, "V·s/rad"),
                Control("speed_p", "Speed P", 0, 2, 0.05, Gains.speed_p, "rad·s/m"),
                Control("speed_i", "Speed I", 0, 2, 0.05, Gains.speed_i, "rad/m"),
                Control("position_p", "Distance P", 0, 2, 0.05, Gains.position_p, "1/s"),
            ]),
            Controller("cpp", "C++ controller", "The code meant for the real robot, with its own "
                       "filter and safety cut-offs. Knock it past 30°, or unplug the IMU under "
                       "Sensors. After a fault it stays off until you press Reset.", []),
            Controller("planned", "Move 1 m by plan", "Follows a saved motion to 1 m from "
                       "the start, and stays there. It ignores Go to and Face.", []),
        ]  # fmt: skip

    def make_law(self, name):
        return {"pid": Pid, "planned": planned_move}[name](self.plant)

    def make_controller(self, name):
        return CppController(self.plant) if name == "cpp" else super().make_controller(name)

    def change_law(self, law, name, value):
        law.gains = replace(law.gains, **{name: value})

    def drive_inputs(self, drives):
        return np.array([drives["forward"], -drives["turn"]])

    def drive_values(self, inputs):
        return {"forward": inputs[0], "turn": -inputs[1]}

    def start_state(self, start):
        return np.array([0, np.radians(start["pitch"]), -np.radians(start["heading"]),
                         start["speed"], np.radians(start["pitch_rate"]), 0])  # fmt: skip

    def goal(self, time, goals):
        return np.array([goals["position"], 0, -np.radians(goals["heading"]), 0, 0, 0])

    def control(self, controller, rng):
        measured = self.true_plant.measure(self.model, self.data)
        noise = self.noise["level"] * self.plant.noise
        measured = measured + noise * rng.standard_normal(len(measured))
        if self.noise["imu_off"]:
            measured[2:4] = self._imu  # the last sample, over and over
        self._imu = measured[2:4].copy()
        controller.imu_works = not self.noise["imu_off"]
        goal = self.aim()
        if type(controller.law) is Mpc:
            goal[3:] = 0  # it plans for a goal that stands still, and overshoots when told of a speed
        planned = isinstance(controller.law, Follow)
        return controller.act(measured, None if planned else goal)

    _imu = np.zeros(2)

    def mode(self, controller):
        if isinstance(controller, CppController):
            return controller.status
        return super().mode(controller)

    def read(self):
        distance, pitch, yaw, *_ = self.true_plant.read(self.model, self.data)
        left, right = np.clip(self.data.ctrl, *self.model.actuator_ctrlrange[0])
        return {
            "pitch": np.degrees(pitch), "position": distance, "heading": -np.degrees(yaw),
            "forward": (left + right) / 2, "turn": (left - right) / 2,
        }  # fmt: skip

    def after_pose(self):
        """Stand it on its wheels again, where it was put."""
        place = self.data.qpos[:2].copy()
        state = self.true_plant.read(self.model, self.data)
        state[1] = np.clip(state[1], -np.pi / 2, np.pi / 2)
        state[3:] = 0
        self.true_plant.write(self.model, self.data, state)
        self.data.qpos[:3] = *place, self.true_plant.params.radius
