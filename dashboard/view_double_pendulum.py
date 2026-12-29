"""The double pendulum on the dashboard."""

import sys
from dataclasses import replace

import numpy as np

from describe import Control, Controller, Drive, Reading
from plant_view import SYSTEMS_FOLDER, PlantView

sys.path.append(str(SYSTEMS_FOLDER / "double_pendulum"))
import double_pendulum as dp  # noqa: E402

DEFAULTS = dp.Params()


def gain_settings(gains):
    """Sliders that reach twice as far as the gains found, each way."""
    names = {"p": ("Angle P", "N/rad"), "i": ("Angle I", "N/(rad·s)"), "d": ("Angle D", "N·s/rad"),
             "cart_p": ("Cart P", "N/m"), "cart_d": ("Cart D", "N·s/m")}  # fmt: skip
    settings = []
    for key, (label, unit) in names.items():
        gain = getattr(gains, key)
        step = 10.0 ** np.floor(np.log10(abs(gain)) - 1)  # about 1% of the slider
        reach = float(round(np.ceil(2 * abs(gain) / step) * step, 6))
        settings.append(Control(key, label, -reach, reach, float(round(step, 6)), gain, unit))
    return settings


class View(PlantView):
    folder = "double_pendulum"
    plant_class = dp.DoublePendulum
    view = {"centre": (0, 0, 0), "width": 3.4, "height": 1.9}
    environment = "bench"
    drives = [
        Drive("force", "Force on the cart", -20, 20, 0.5, 0, "N", body="cart",
              negative="Push left", positive="Push right"),
    ]  # fmt: skip
    start = [
        Control("angle1", "Lower rod angle", -180, 180, 0.5, 3, "°"),
        Control("angle2", "Upper rod angle", -180, 180, 0.5, 3, "°"),
        Control("position", "Cart position", -1.4, 1.4, 0.01, 0, "m"),
        Control("velocity", "Cart speed", -3, 3, 0.05, 0, "m/s"),
        Control("angle_rate1", "Lower rod speed", -360, 360, 5, 0, "°/s"),
        Control("angle_rate2", "Upper rod speed", -360, 360, 5, 0, "°/s"),
    ]
    goals = [Control("position", "Wanted cart position", -0.8, 0.8, 0.05, 0, "m")]
    params = [
        Control("cart_mass", "Cart mass", 0.1, 3, 0.05, DEFAULTS.cart_mass, "kg"),
        Control("mass1", "Lower rod mass", 0.05, 1, 0.01, DEFAULTS.mass1, "kg"),
        Control("mass2", "Upper rod mass", 0.05, 1, 0.01, DEFAULTS.mass2, "kg"),
        Control("length1", "Lower rod length", 0.1, 0.8, 0.01, DEFAULTS.length1, "m"),
        Control("length2", "Upper rod length", 0.1, 0.8, 0.01, DEFAULTS.length2, "m"),
        Control("cart_damping", "Cart friction", 0, 5, 0.05, DEFAULTS.cart_damping, "N·s/m"),
        Control("hinge_damping", "Hinge friction", 0, 0.05, 0.001, DEFAULTS.hinge_damping,
                "N·m·s/rad"),
        Control("gravity", "Gravity", 0, 20, 0.01, DEFAULTS.gravity, "m/s²"),
    ]  # fmt: skip
    readings = [
        Reading("angle1", "Lower rod angle", -180, 180, 1, "°", geom="rod1"),
        Reading("angle2", "Upper rod angle", -180, 180, 1, "°", geom="rod2"),
        Reading("position", "Cart position", -1.5, 1.5, 3, "m", geom="cart"),
        Reading("force", "Force on the cart", -20, 20, 1, "N"),
    ]
    grab = ("cart", "rod1", "rod2")
    pose_joints = ("slide", "hinge1", "hinge2")

    twins = {1: (2,)}
    lqr_settings = [
        Control("tolerance_0", "Accepted cart error", 0.02, 1, 0.01, 0.2, "m"),
        Control("tolerance_1", "Accepted lean", 0.5, 15, 0.5, 3, "°"),
        Control("input_tolerance", "Accepted force", 0.5, 20, 0.5, 2, "N"),
    ]
    mpc_settings = [
        Control("limit_0", "Cart limit", 0.1, 1.45, 0.05, 1.35, "m"),
        Control("limit_1", "Lean limit", 2, 40, 1, 30, "°"),
        Control("input_limit", "Force limit", 1, 20, 0.5, 20, "N"),
        Control("horizon", "Look-ahead", 0.02, 1, 0.02, 0.5, "s"),
    ]

    def own_controllers(self):
        return [
            Controller("pid", "PID on the bend", "One PID loop on the angle between the two rods, "
                       "and a PD loop on the cart.", gain_settings(dp.GAINS["bend"])),
            Controller("pid-upper", "PID on the upper rod", "Watches only the upper rod and the "
                       "cart. It balances, but only just.", gain_settings(dp.GAINS["upper"])),
            Controller("pid-lower", "PID on the lower rod", "The obvious choice after the cart "
                       "pendulum. It falls, even with the best gains we found.",
                       gain_settings(dp.GAINS["lower"])),
            Controller("planned", "Swing-up by plan", "Follows a saved motion, then balances. If "
                       "the rods are swinging, it calms them first. Set both start angles to 180° "
                       "to begin hanging.", []),
        ]  # fmt: skip

    def make_law(self, name):
        if name == "planned":
            return dp.swing_up(self.plant)
        watched = {"pid": "bend", "pid-upper": "upper", "pid-lower": "lower"}[name]
        return dp.Pid(self.plant, dp.GAINS[watched])

    def change_law(self, law, name, value):
        law.gains = replace(law.gains, **{name: value})

    def height(self):
        p = self.true_plant.params
        return 2 * (p.length1 + p.length2) + 0.3

    def drive_inputs(self, drives):
        return np.array([drives["force"]])

    def start_state(self, start):
        turns = np.radians([start[k] for k in ("angle1", "angle2", "angle_rate1", "angle_rate2")])
        return np.array([start["position"], *turns[:2], start["velocity"], *turns[2:]])

    def goal(self, time, goals):
        return np.array([goals["position"], 0, 0, 0, 0, 0])

    def read(self):
        state = self.plant.wrap(self.plant.read(self.model, self.data))
        return {
            "angle1": np.degrees(state[1]),
            "angle2": np.degrees(state[2]),
            "position": state[0],
            "force": self.data.ctrl[0],
        }
