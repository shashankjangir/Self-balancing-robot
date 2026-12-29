"""Lesson 8: every method on the same tests. Writes to results/."""

from concurrent.futures import ProcessPoolExecutor

import numpy as np

import cart_pendulum as cp
import drawing
from kalman import LqrKalman
from learned import LearnedCart, trained
from lqr import Lqr
from mpc import Mpc
from pid import Pid
from swing_up import EnergySwingUp, PlannedSwingUp
from trials import Noise, effort, furthest_cart, recovery_time, simulate

SEEDS = range(5)
MISSING = "Not trained yet"
WRONG = cp.Params(cart_mass=0.6, pole_mass=0.26, cart_damping=0.5)  # not told to the controllers

BALANCE = {
    "PID": Pid,
    "LQR": Lqr,
    "LQR and Kalman filter": LqrKalman,
    "MPC": Mpc,
    "Learned: balance": lambda: LearnedCart("balance"),
}
SWING = {
    "Energy": EnergySwingUp,
    "Optimised plan": PlannedSwingUp,
    "Learned: swing-up": lambda: LearnedCart("swing-up"),
}


def seconds(value):
    return f"{value:.2f} s" if np.isfinite(value) else "Never"


def is_missing(name):
    return name.startswith("Learned") and not trained(name.split(": ")[1])


def balance_row(name):
    if is_missing(name):
        return [name, MISSING, *[""] * 5]
    controller = BALANCE[name]()
    recovery, cart = recovery_time(controller), furthest_cart(controller)
    noisy = [recovery_time(controller, noise=Noise(), seed=s) <= 3 for s in SEEDS]
    return [
        name,
        f"{seconds(recovery)}, {drawing.verdict(recovery <= 3).lower()}",
        f"±{cart:.3f} m, {drawing.verdict(cart <= 0.05).lower()}",
        f"{abs(simulate(controller, 0, 20, side_push=1)[1][-1, 0]):.3f} m",
        f"{effort(simulate(controller, 10, 10)[2]):.1f} N²·s",
        seconds(recovery_time(controller, params=WRONG)),
        f"{sum(noisy)} of {len(noisy)}",
    ]


def swing_row(name):
    if is_missing(name):
        return [name, MISSING, "", "", ""]
    controller = SWING[name]()
    time = recovery_time(controller, 180, 15)
    return [
        name, f"{seconds(time)}, {drawing.verdict(time <= 10).lower()}",
        f"{effort(simulate(controller, 180, 10)[2]):.1f} N²·s",
        seconds(recovery_time(controller, 180, 15, params=WRONG)),
        seconds(recovery_time(controller, 180, 15, noise=Noise())),
    ]  # fmt: skip


if __name__ == "__main__":
    with ProcessPoolExecutor(max_workers=2) as pool:
        balance = list(pool.map(balance_row, BALANCE))
        swing = list(pool.map(swing_row, SWING))
    drawing.write_results(
        "lesson8_targets", "Every method on the same tests",
        "Balancing. Recovery must be within 3 s, and the cart must stay within ±0.05 m.",
        drawing.table(["Method", "Recovers from 10°", "Furthest cart in 30 s", "Off centre under 1 N",
                       "Effort", "Recovery, wrong model", "Recovers with noise"], balance),
        "Swinging up from hanging. It must be upright within 10 s.",
        drawing.table(["Method", "Upright after", "Effort", "Wrong model", "With noise"], swing),
        f"Wrong model: cart {WRONG.cart_mass} kg, pole {WRONG.pole_mass} kg and cart friction "
        f"{WRONG.cart_damping} N·s/m, instead of {cp.DEFAULTS.cart_mass}, {cp.DEFAULTS.pole_mass} "
        f"and {cp.DEFAULTS.cart_damping}. Noise: that of lesson 4.",
    )  # fmt: skip
