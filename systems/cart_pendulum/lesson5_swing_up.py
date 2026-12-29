"""Lesson 5: swing the pole up from hanging. Writes to results/.

Uses the saved plan. To work out the plan again, run plan_swing_up.py.
"""

from concurrent.futures import ProcessPoolExecutor

import matplotlib.pyplot as plt
import numpy as np

import cart_pendulum as cp
import drawing
from drawing import CART, FORCE, INK, OTHER, POLE, style
from swing_up import EnergySwingUp, PlannedSwingUp
from trials import EXACT, Noise, effort, recovery_time, simulate


class NoFeedback(PlannedSwingUp):
    FEEDBACK = False


CONTROLLERS = {
    "Energy": EnergySwingUp,
    "Plan with feedback": PlannedSwingUp,
    "Plan without feedback": NoFeedback,
}
HEAVIER = cp.Params(cart_mass=0.55, pole_mass=0.22, cart_damping=0.3)
CONDITIONS = {
    "Exactly as modelled": (cp.DEFAULTS, EXACT),
    "Pole 30% heavier": (cp.Params(pole_mass=0.26), EXACT),
    "Pole 30% lighter": (cp.Params(pole_mass=0.14), EXACT),
    "Cart 20% heavier": (cp.Params(cart_mass=0.6), EXACT),
    "Pole 10% longer": (cp.Params(pole_length=0.66), EXACT),
    "Cart friction 5 times higher": (cp.Params(cart_damping=0.5), EXACT),
    "Masses 10% heavier, cart friction 3 times higher": (HEAVIER, EXACT),
    "Lesson 4's sensor noise": (cp.DEFAULTS, Noise()),
}


def from_upright(states):
    return np.degrees(np.abs(cp.wrap(states[:, 1])))


def plot_comparison():
    fig, axes = plt.subplots(3, 1, figsize=(8, 6.6), sharex=True)
    for name, controller, colours in (
        ("Energy", EnergySwingUp(), (OTHER,) * 3),
        ("Plan with feedback", PlannedSwingUp(), (POLE, CART, FORCE)),
    ):
        times, states, forces = simulate(controller, 180, 5)
        for ax, values, colour in zip(axes, (from_upright(states), states[:, 0], forces), colours):
            ax.plot(times, values, color=colour, lw=2, label=name)
    for ax, title in zip(
        axes, ("Pole, degrees away from upright", "Cart position (metres)", "Force (newtons)")
    ):
        style(ax, title)
        ax.legend(frameon=False, fontsize=9, labelcolor=INK)
    drawing.finish(fig, "lesson5_comparison", axes[-1])


def plot_feedback():
    """The same plan on a cart that is not quite the one it was made for."""
    fig, ax = plt.subplots(figsize=(8, 3.4))
    for name, colour in (("Plan without feedback", OTHER), ("Plan with feedback", POLE)):
        times, states, _ = simulate(CONTROLLERS[name](), 180, 8, params=HEAVIER)
        ax.plot(times, from_upright(states), color=colour, lw=2, label=name)
    style(ax, "Pole, degrees away from upright. Masses 10% heavier, cart friction 3 times higher")
    ax.legend(frameon=False, fontsize=9, labelcolor=INK, loc="lower right", bbox_to_anchor=(1, 0.08))
    drawing.finish(fig, "lesson5_feedback", ax)


def time_upright(job):
    name, condition = job
    params, noise = CONDITIONS[condition]
    return recovery_time(CONTROLLERS[name](), 180, 15, params=params, noise=noise)


def write_tables():
    rows = []
    for name in ("Energy", "Plan with feedback"):
        _, states, forces = simulate(CONTROLLERS[name](), 180, 10)
        when = recovery_time(CONTROLLERS[name](), 180, 30)
        rows.append([
            name, f"{when:.2f} s", f"{np.abs(forces).max():.1f} N", f"{effort(forces):.1f} N²·s",
            f"±{np.abs(states[:, 0]).max():.2f} m", drawing.verdict(when <= 10),
        ])  # fmt: skip
    jobs = [(name, condition) for condition in CONDITIONS for name in CONTROLLERS]
    with ProcessPoolExecutor(max_workers=4) as pool:
        found = list(pool.map(time_upright, jobs))
    cells = [f"{t:.1f} s" if np.isfinite(t) else "Not in 15 s" for t in found]
    width = len(CONTROLLERS)
    robust = [[c, *cells[i * width : (i + 1) * width]] for i, c in enumerate(CONDITIONS)]
    drawing.write_results(
        "lesson5_targets", "Swinging up from hanging",
        "Target: upright within 10 s.",
        drawing.table(["Method", "Upright after", "Peak force", "Effort", "Cart travel", "Result"], rows),
        "Time until upright when the simulated cart differs from the model:",
        drawing.table(["Cart", *CONTROLLERS], robust),
    )  # fmt: skip


if __name__ == "__main__":
    write_tables()
    plot_comparison()
    plot_feedback()
    drawing.record(simulate(PlannedSwingUp(), 180, 5)[1], "lesson5_swing_up")
