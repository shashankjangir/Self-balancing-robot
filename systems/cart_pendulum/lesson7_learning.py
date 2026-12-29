"""Lesson 7: test the policies that were trained, if any. Writes to results/.

This never trains. Train on the dashboard, or with systems/train.py.
"""

import matplotlib.pyplot as plt
import numpy as np

import cart_pendulum as cp
import drawing
from cart_plant import CartPendulum
from drawing import CART, FORCE, INK, OTHER, POLE, style
from learned import LearnedCart, path, trained
from lqr import Lqr
from swing_up import PlannedSwingUp
from trials import effort, recovery_time, simulate, target_rows


def plot_reward():
    """What each task pays at each pole angle, with everything else at rest in the middle."""
    plant = CartPendulum()
    angles = np.linspace(-180, 180, 361)
    states = np.zeros((4, len(angles)))
    states[1] = np.radians(angles)
    fig, ax = plt.subplots(figsize=(8, 2.8))
    for task, colour in (("balance", POLE), ("swing-up", CART)):
        reward = plant.reward(states, np.zeros((1, len(angles))), task)
        if task == "balance":
            reward[plant.failed(states, task)] = np.nan
        ax.plot(angles, reward, color=colour, lw=2, label=task.capitalize())
    style(ax, "Reward for one moment")
    ax.legend(frameon=False, fontsize=9, labelcolor=INK)
    ax.set_xticks(range(-180, 181, 45))
    drawing.finish(fig, "lesson7_reward", ax, "Pole angle (degrees)")


def plot_run(task, start, compared):
    fig, axes = plt.subplots(3, 1, figsize=(8, 6.4), sharex=True)
    for name, controller, colours in (
        (type(compared).__name__, compared, (OTHER,) * 3),
        ("Learned", LearnedCart(task), (POLE, CART, FORCE)),
    ):
        times, states, forces = simulate(controller, start, 6)
        for ax, values, colour in zip(
            axes, (np.degrees(cp.wrap(states[:, 1])), states[:, 0], forces), colours
        ):
            ax.plot(times, values, color=colour, lw=1.8, label=name)
    for ax, title in zip(
        axes, ("Pole angle (degrees)", "Cart position (metres)", "Force (newtons)")
    ):
        style(ax, title)
        ax.legend(frameon=False, fontsize=9, labelcolor=INK)
    drawing.finish(fig, f"lesson7_{task}", axes[-1])


def write_tables():
    rows = []
    if trained("balance"):
        policy = LearnedCart("balance")
        for lqr, learned in zip(target_rows(Lqr()), target_rows(policy)):
            rows.append([*lqr[:3], learned[2], drawing.verdict(learned[3])])
        plot_run("balance", 10, Lqr())
    else:
        rows += [[*row[:3], "Not trained yet", ""] for row in target_rows(Lqr())]
    planned = PlannedSwingUp()
    swing = ["Swing up from hanging", "within 10 s", f"{recovery_time(planned, 180, 15):.2f} s (plan)"]
    if trained("swing-up"):
        policy = LearnedCart("swing-up")
        seconds = recovery_time(policy, 180, 15)
        found = f"{seconds:.2f} s" if np.isfinite(seconds) else "Not in 15 s"
        rows.append([*swing, found, drawing.verdict(seconds <= 10)])
        plot_run("swing-up", 180, planned)
        print("Effort:", round(effort(simulate(policy, 180, 10)[2]), 1), "N^2 s")
    else:
        rows.append([*swing, "Not trained yet", ""])
    notes = []
    for task in CartPendulum.tasks:
        if trained(task):
            with np.load(path(task)) as saved:
                notes.append([task, f"{float(saved['steps']) / 1e6:.1f} million"])
    drawing.write_results(
        "lesson7_targets", "Learned policies compared with designed controllers",
        drawing.table(["Target", "Required", "Designed (LQR or plan)", "Learned", "Result"], rows),
        *([drawing.table(["Policy", "Practice steps"], notes)] if notes else []),
    )  # fmt: skip


if __name__ == "__main__":
    plot_reward()
    write_tables()
