"""The ballbot on the dashboard."""

import sys
from dataclasses import replace

import numpy as np

from describe import Control, Controller, Drive, Preset, Reading, Steering
from plant_view import SYSTEMS_FOLDER, PlantView

sys.path.append(str(SYSTEMS_FOLDER / "ballbot"))
import ballbot  # noqa: E402

DEFAULTS, GAINS = ballbot.Ballbot.Params(), ballbot.Gains()


class View(PlantView):
    folder = "ballbot"
    plant_class = ballbot.Ballbot
    view = {"centre": (0, 0, 0.42), "width": 1.6, "height": 1.05}
    environment = "floor"
    follow = "body"
    steering = Steering("floor", places=(0, 1), speeds=(4, 5), most=(0.5, 0.5), pick_up=(0.5, 0.5),
                        leash=(0.4, 0.4))  # fmt: skip
    drives = [
        Drive("push_x", "Torque towards x", -3, 3, 0.05, 0, "N·m", body="body", axis=(1, 0, 0),
              negative="Drive left", positive="Drive right"),
        Drive("push_y", "Torque towards y", -3, 3, 0.05, 0, "N·m", body="body", axis=(0, 1, 0),
              negative="Drive nearer", positive="Drive away", keys=("ArrowDown", "ArrowUp")),
    ]  # fmt: skip
    start = [
        Control("lean_x", "Lean towards x", -30, 30, 0.5, 2, "°"),
        Control("lean_y", "Lean towards y", -30, 30, 0.5, 1, "°"),
        Control("x", "Position x", -1.5, 1.5, 0.05, 0, "m"),
        Control("y", "Position y", -1.5, 1.5, 0.05, 0, "m"),
        Control("speed_x", "Speed x", -1.5, 1.5, 0.1, 0, "m/s"),
        Control("speed_y", "Speed y", -1.5, 1.5, 0.1, 0, "m/s"),
    ]
    presets_name = "Ball"
    presets = [
        Preset(name, {"ball_radius": radius, "ball_mass": mass})
        for name, radius, mass in (
            ("The planned ball", DEFAULTS.ball_radius, DEFAULTS.ball_mass),
            ("Football, size 5", 0.11, 0.43),
            ("Basketball", 0.12, 0.62),
            ("Volleyball", 0.105, 0.27),
            ("Small football", 0.075, 0.3),
            ("Playground ball", 0.15, 0.9),
            ("Medicine ball, 5 kg", 0.13, 5.0),
        )
    ]
    params = [
        Control("ball_radius", "Ball radius", 0.075, 0.15, 0.005, DEFAULTS.ball_radius, "m"),
        Control("ball_mass", "Ball mass", 0.1, 8, 0.01, DEFAULTS.ball_mass, "kg"),
        Control("body_mass", "Body mass", 3, 20, 0.5, DEFAULTS.body_mass, "kg"),
        Control("com_height", "Centre of mass height", 0.2, 0.7, 0.01, DEFAULTS.com_height, "m"),
        Control("ball_friction", "Ball friction", 0, 0.2, 0.005, DEFAULTS.ball_friction, "N·m·s/rad"),
        Control("gravity", "Gravity", 0, 20, 0.01, DEFAULTS.gravity, "m/s²"),
    ]
    readings = [
        Reading("lean_x", "Lean towards x", -30, 30, 1, "°", geom="torso"),
        Reading("lean_y", "Lean towards y", -30, 30, 1, "°", geom="collar"),
        Reading("x", "Position x", -1.5, 1.5, 3, "m", geom="ball"),
        Reading("y", "Position y", -1.5, 1.5, 3, "m", geom="wheel_1"),
        Reading("torque_x", "Torque towards x", -3, 3, 2, "N·m"),
        Reading("torque_y", "Torque towards y", -3, 3, 2, "N·m"),
    ]
    goals = [
        Control("x", "Target x", -1.5, 1.5, 0.05, 0, "m"),
        Control("y", "Target y", -1.5, 1.5, 0.05, 0, "m"),
        Control("radius", "Circle radius", 0, 1, 0.05, 0.4, "m"),
        Control("period", "Time per lap (0 is off)", 0, 20, 0.5, 0, "s"),
    ]
    grab = ("body", "ball")
    pose_joints = ("float",)
    grab_strength = 40.0
    twins = {0: (1,), 2: (3,), 4: (5,)}

    lqr_settings = [
        Control("tolerance_0", "Accepted position error", 0.02, 0.5, 0.01, 0.1, "m"),
        Control("tolerance_2", "Accepted lean", 1, 20, 0.5, 5, "°"),
        Control("input_tolerance", "Accepted torque", 0.2, 3, 0.1, 1, "N·m"),
    ]
    mpc_settings = [
        Control("limit_2", "Lean limit", 1, 25, 0.5, 12, "°"),
        Control("limit_4", "Speed limit", 0.2, 3, 0.1, 3, "m/s"),
        Control("input_limit", "Torque limit", 0.5, 3, 0.1, 3, "N·m"),
        Control("horizon", "Look-ahead", 0.02, 1.5, 0.02, 0.5, "s"),
    ]

    def own_controllers(self):
        note = "Follows a saved motion and then holds the end. Press Reset to see it again."
        return [
            Controller("pid", "PID", "One lean loop and one position loop for x, and the same again for y.", [
                Control("lean_p", "Lean P", 0, 60, 1, GAINS.lean_p, "N·m/rad"),
                Control("lean_d", "Lean D", 0, 12, 0.5, GAINS.lean_d, "N·m·s/rad"),
                Control("position_p", "Position P", 0, 0.5, 0.01, GAINS.position_p, "rad/m"),
                Control("position_i", "Position I", 0, 0.3, 0.01, GAINS.position_i, "rad/m·s"),
                Control("position_d", "Position D", 0, 0.6, 0.01, GAINS.position_d, "rad·s/m"),
            ]),
            Controller("planned", "Planned move: 1 m along x", note, []),
            Controller("planned-diagonal", "Planned move: 1 m diagonally", note, []),
        ]  # fmt: skip

    def make_law(self, name):
        if name == "pid":
            return ballbot.Pid(self.plant)
        return ballbot.follow(self.plant, "diagonal" if name == "planned-diagonal" else "move")

    def change_law(self, law, name, value):
        law.gains = replace(law.gains, **{name: value})

    def start_state(self, start):
        leans = np.radians([start["lean_x"], start["lean_y"]])
        return np.array([start["x"], start["y"], *leans, start["speed_x"], start["speed_y"], 0, 0])

    def read(self):
        x, y, lean_x, lean_y = self.plant.read(self.model, self.data)[:4]
        torque_x, torque_y = self.plant.torques(self.data)
        return {"lean_x": np.degrees(lean_x), "lean_y": np.degrees(lean_y), "x": x, "y": y,
                "torque_x": torque_x, "torque_y": torque_y}  # fmt: skip

    def set_param(self, name, value):
        super().set_param(name, value)
        if name == "ball_radius":
            self.after_pose()

    def apply(self, inputs):
        """The controllers think of the planned ball. The wheels push on the surface of the real one,
        so the same push turns a bigger ball with more torque."""
        limits = self.plant.limits
        size = self.true_plant.params.ball_radius / self.plant.params.ball_radius
        self.true_plant.apply(self.data, np.clip(inputs, -limits, limits) * size)

    def goal(self, time, goals):
        state = np.zeros(8)
        if goals["period"] > 0:
            state = self.plant.circle(time, goals["radius"], goals["period"])
        state[:2] += goals["x"], goals["y"]
        return state

    def after_pose(self):
        """The ball always stands on the floor."""
        self.data.qpos[2] = self.true_plant.params.ball_radius
