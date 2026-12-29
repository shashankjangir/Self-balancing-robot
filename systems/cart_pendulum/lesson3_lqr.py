"""Lesson 3: balance the pole with LQR and compare it with PID. Writes to results/."""

import matplotlib.pyplot as plt
import numpy as np

import drawing
from drawing import CART, FORCE, INK, MUTED, OTHER, POLE, style
from lqr import Lqr, Tolerances
from pid import Pid
from trials import effort, largest_recoverable_lean, simulate, target_rows


def plot_comparison():
    fig, axes = plt.subplots(3, 1, figsize=(8, 6.4), sharex=True)
    for name, controller, colours in (
        ("PID", Pid(), (OTHER,) * 3),
        ("LQR", Lqr(), (POLE, CART, FORCE)),
    ):
        times, states, forces = simulate(controller, 10, 4)
        for ax, values, colour in zip(
            axes, (np.degrees(states[:, 1]), states[:, 0], forces), colours
        ):
            ax.plot(times, values, color=colour, lw=2, label=name)
    for ax, title in zip(
        axes, ("Pole angle (degrees)", "Cart position (metres)", "Force (newtons)")
    ):
        style(ax, title)
        ax.legend(frameon=False, fontsize=9, labelcolor=INK)
    fig.suptitle("Starting with a 10° lean", x=0.012, ha="left", fontsize=12, color=INK)
    drawing.finish(fig, "lesson3_comparison", axes[-1])


def plot_tolerances():
    """The same controller, told to be mean, normal or generous with force."""
    fig, axes = plt.subplots(2, 3, figsize=(10, 4.6), sharex=True, sharey="row")
    for column, newtons in enumerate((0.5, 2, 10)):
        times, states, forces = simulate(Lqr(Tolerances(force=newtons)), 10, 4)
        axes[0, column].plot(times, states[:, 0], color=CART, lw=1.8)
        axes[1, column].plot(times, forces, color=FORCE, lw=1.8)
        style(axes[0, column])
        style(axes[1, column])
        axes[0, column].set_title(f"Force tolerance {newtons} N", loc="left", fontsize=11, color=INK)
        axes[1, column].set_xlabel("Time (seconds)", fontsize=9, color=MUTED)
    axes[0, 0].set_ylabel("Cart position (metres)", fontsize=9, color=MUTED)
    axes[1, 0].set_ylabel("Force (newtons)", fontsize=9, color=MUTED)
    drawing.finish(fig, "lesson3_tolerances", axes[1, 1])


def write_tables():
    pid, lqr = Pid(), Lqr()
    targets = [
        [p[0], p[1], p[2], q[2], drawing.verdict(q[3])]
        for p, q in zip(target_rows(pid), target_rows(lqr))
    ]
    extra = [["Largest starting lean recovered"]
             + [f"{largest_recoverable_lean(c)}°" for c in (pid, lqr)]]  # fmt: skip
    pushed = [simulate(c, 0, 20, side_push=1)[1][-1, 0] for c in (pid, lqr)]
    extra.append(["Off centre under a steady 1 N push"] + [f"{abs(x):.3f} m" for x in pushed])
    efforts = [effort(simulate(c, 10, 10)[2]) for c in (pid, lqr)]
    extra.append(["Effort to recover from 10°"] + [f"{e:.1f} N²·s" for e in efforts])
    drawing.write_results(
        "lesson3_targets", "LQR compared with PID",
        drawing.table(["Target", "Required", "PID", "LQR", "LQR result"], targets),
        drawing.table(["Other measurements", "PID", "LQR"], extra),
    )  # fmt: skip


if __name__ == "__main__":
    print("Gains for x, theta, x_dot, theta_dot:", Lqr().gains.round(1))
    write_tables()
    plot_comparison()
    plot_tolerances()
    drawing.record(simulate(Lqr(), 30, 4)[1], "lesson3_lqr")
