"""The ball and plate on the dashboard."""

import sys
from pathlib import Path

import numpy as np

from describe import Control, Controller, Drive, Reading
from plant_view import PlantView

sys.path.append(str(Path(__file__).parents[1] / "systems" / "ball_and_plate"))
import ball_and_plate as bp  # noqa: E402

DEFAULTS, GAINS = bp.Params(), bp.Gains()


class View(PlantView):
    folder = "ball_and_plate"
    plant_class = bp.BallAndPlate
    view = {"centre": (0, 0, 0.12), "width": 0.5, "height": 0.36}
    environment = "bench"
    drives = [
        Drive("tilt_x", "Tilt left and right", -12, 12, 0.5, 0, "°", body="plate", axis=(1, 0, 0),
              negative="Tilt left", positive="Tilt right"),
        Drive("tilt_y", "Tilt forwards and back", -12, 12, 0.5, 0, "°", body="plate", axis=(0, 1, 0),
              negative="Tilt to the front", positive="Tilt to the back",
              keys=("ArrowDown", "ArrowUp")),
    ]  # fmt: skip
    start = [
        Control("x", "Ball x", -0.14, 0.14, 0.01, 0.08, "m"),
        Control("y", "Ball y", -0.14, 0.14, 0.01, 0.05, "m"),
        Control("vx", "Ball speed in x", -0.6, 0.6, 0.05, 0, "m/s"),
        Control("vy", "Ball speed in y", -0.6, 0.6, 0.05, 0, "m/s"),
    ]
    params = [
        Control("ball_mass", "Ball mass", 0.01, 0.5, 0.01, DEFAULTS.ball_mass, "kg"),
        Control("ball_radius", "Ball radius", 0.01, 0.03, 0.001, DEFAULTS.ball_radius, "m"),
        Control("friction", "Plate friction", 0, 1.5, 0.01, DEFAULTS.friction, ""),
        Control("servo_lag", "Servo lag", 0.01, 0.2, 0.01, DEFAULTS.servo_lag, "s"),
        Control("gravity", "Gravity", 1, 20, 0.01, DEFAULTS.gravity, "m/s²"),
    ]
    readings = [
        Reading("x", "Ball x", -0.15, 0.15, 3, "m", geom="ball"),
        Reading("y", "Ball y", -0.15, 0.15, 3, "m", geom="line_y"),
        Reading("tilt_x", "Tilt x", -12, 12, 1, "°", geom="arm_x"),
        Reading("tilt_y", "Tilt y", -12, 12, 1, "°", geom="arm_y"),
    ]
    goals = [
        Control("x", "Target x", -0.14, 0.14, 0.01, 0, "m"),
        Control("y", "Target y", -0.14, 0.14, 0.01, 0, "m"),
        Control("radius", "Circle radius", 0, 0.12, 0.01, 0, "m"),
        Control("period", "Time for one circle", 1, 12, 0.5, bp.CIRCLE_PERIOD, "s"),
    ]
    grab = ("ball", "plate")
    grab_strength = 150.0  # enough for a long pull to overpower a servo
    pose_joints = ("ball", "tilt_x", "tilt_y")
    lqr_settings = [
        Control("tolerance_0", "Accepted ball error", 0.005, 0.1, 0.005, 0.02, "m"),
        Control("input_tolerance", "Accepted tilt", 0.01, 0.2, 0.01, round(bp.BallAndPlate.input_tolerances[0], 2), "rad"),
    ]  # fmt: skip
    mpc_settings = [
        Control("limit_0", "Keep the ball within", 0.03, 0.14, 0.01, 0.13, "m"),
        Control("input_limit", "Tilt limit", 2, 12, 0.5, 12, "°"),
        Control("horizon", "Look-ahead", 0.02, 1, 0.02, 0.5, "s"),
    ]
    twins = {0: (1,)}  # x and y share a slider

    def own_controllers(self):
        return [
            Controller("pid", "PID", "Two separate loops: x sets one tilt and y sets the other.", [
                Control("p", "P", 0, 10, 0.1, GAINS.p, "rad/m"),
                Control("i", "I", 0, 5, 0.1, GAINS.i, "rad/m·s"),
                Control("d", "D", 0, 3, 0.1, GAINS.d, "rad·s/m"),
            ]),
            Controller("planned", "Planned move", "Takes the ball to the front left corner, then "
                       "across to the back right along a saved plan. It ignores the targets. "
                       "Press Reset to see it again.", []),
        ]  # fmt: skip

    def make_law(self, name):
        return {"pid": bp.Pid, "planned": bp.PlannedMove}[name](self.plant)

    def change_law(self, law, name, value):
        setattr(law.gains, name, value)

    def drive_inputs(self, drives):
        return np.radians([drives["tilt_x"], drives["tilt_y"]])

    def start_state(self, start):
        return np.array([start["x"], start["y"], 0, 0, start["vx"], start["vy"]])

    def read(self):
        x, y, tilt_x, tilt_y, *_ = self.true_plant.read(self.model, self.data)
        return {"x": x, "y": y, "tilt_x": np.degrees(tilt_x), "tilt_y": np.degrees(tilt_y)}

    def goal(self, time, goals):
        return bp.circle(goals["radius"], goals["period"], (goals["x"], goals["y"]))(time)

    def after_pose(self):
        """Put the ball back on the plate, at rest, wherever it was let go."""
        state = self.true_plant.read(self.model, self.data)
        most = np.array([0.14, 0.14, *self.plant.limits, 0, 0])
        self.true_plant.write(self.model, self.data, np.clip(state, -most, most))

    def control(self, controller, rng):
        if self.true_plant.fallen(self.data):
            controller.reset()  # nothing to balance: level the plate and wait for the ball
            return np.zeros(2)
        return super().control(controller, rng)

    def mode(self, controller):
        return "The ball is off the plate" if self.true_plant.fallen(self.data) else super().mode(controller)
