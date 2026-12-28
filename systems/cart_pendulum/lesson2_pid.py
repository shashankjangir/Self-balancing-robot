"""Lesson 2: balance the pole with PID. Writes the target table, plots and a GIF to results/."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import mujoco
import numpy as np
from PIL import Image

import cart_pendulum as cp
from pid import Gains, Pid
from trials import largest_recoverable_lean, simulate, target_rows

RESULTS = Path(__file__).with_name("results")
FPS = 25
INK, MUTED, GRID = "#191919", "#666666", "#e7e7e7"
POLE, CART, FORCE = "#d9541e", "#1f6fd0", "#00806a"  # as in the 3D view and the dashboard

P_ONLY = Gains(angle_d=0, position_p=0, position_i=0, position_d=0)
ANGLE_ONLY = Gains(position_p=0, position_i=0, position_d=0)
NO_I = Gains(position_i=0)
FULL = Gains()


def style(ax, title=""):
    ax.set_title(title, loc="left", fontsize=10, color=INK)
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.tick_params(colors=MUTED, length=0, labelsize=9)
    ax.spines[:].set_visible(False)


def plot_build_up():
    """The same 10 degree start with one more part of the controller each time."""
    runs = [
        ("P on the angle", P_ONLY),
        ("P and D on the angle", ANGLE_ONLY),
        ("Angle and position loops", FULL),
    ]
    fig, axes = plt.subplots(3, 3, figsize=(10, 6.4), sharex=True, sharey="row")
    for column, (name, gains) in enumerate(runs):
        times, states, forces = simulate(Pid(gains), 10, 6)
        rows = [(np.degrees(states[:, 1]), POLE), (states[:, 0], CART), (forces, FORCE)]
        for ax, (values, colour) in zip(axes[:, column], rows):
            ax.plot(times, values, color=colour, lw=1.8)
            style(ax)
        axes[0, column].set_title(name, loc="left", fontsize=11, color=INK)
        axes[2, column].set_xlabel("Time (seconds)", fontsize=9, color=MUTED)
    axes[0, 0].set_ylim(-30, 30)
    axes[1, 0].set_ylim(-1.05, 1.05)
    axes[2, 0].set_ylim(-10.5, 10.5)
    for ax, label in zip(
        axes[:, 0], ("Pole angle (degrees)", "Cart position (metres)", "Force (newtons)")
    ):
        ax.set_ylabel(label, fontsize=9, color=MUTED)
    fig.suptitle("Starting with a 10° lean", x=0.012, ha="left", fontsize=12, color=INK)
    fig.tight_layout()
    fig.savefig(RESULTS / "lesson2_build_up.png", dpi=140)
    plt.close(fig)


def plot_side_push():
    """What the I term is for: a steady 1 N push that the controller is not told about."""
    fig, ax = plt.subplots(figsize=(8, 3.4))
    for name, gains, colour, offset in (
        ("Without I", NO_I, MUTED, 8),
        ("With I", FULL, CART, 8),
    ):
        times, states, _ = simulate(Pid(gains), 0, 20, side_push=1.0)
        ax.plot(times, states[:, 0], color=colour, lw=2)
        ax.annotate(
            f"{name}: {abs(states[-1, 0]):.2f} m off centre", (times[-1], states[-1, 0]),
            xytext=(0, offset), textcoords="offset points", ha="right", fontsize=9, color=INK,
        )  # fmt: skip
        print(f"Steady 1 N push, {name.lower()}: {states[-1, 0]:+.3f} m after 20 s")
    style(ax, "Cart position in metres, with a steady 1 N push to the right")
    ax.margins(y=0.15)
    ax.set_xlabel("Time (seconds)", fontsize=9, color=MUTED)
    fig.tight_layout()
    fig.savefig(RESULTS / "lesson2_side_push.png", dpi=140)
    plt.close(fig)


def record():
    """The full controller catching a 10 degree lean."""
    _, states, _ = simulate(Pid(FULL), 10, 4)
    model = cp.load_model()
    data = mujoco.MjData(model)
    frames = []
    with mujoco.Renderer(model, 270, 480) as renderer:
        for state in states[:: round(1 / FPS / model.opt.timestep)]:
            data.qpos[:] = state[:2]
            mujoco.mj_forward(model, data)
            renderer.update_scene(data, camera="side")
            frames.append(Image.fromarray(renderer.render()))
    frames[0].save(
        RESULTS / "lesson2_pid.gif", save_all=True, append_images=frames[1:],
        duration=1000 // FPS, loop=0, optimize=True,
    )  # fmt: skip


def write_table():
    lines = ["| Target | Required | Measured | Result |", "|---|---|---|---|"]
    for target, required, measured, passed in target_rows(Pid(FULL)):
        lines.append(f"| {target} | {required} | {measured} | {'Pass' if passed else 'Fail'} |")
    table = "\n".join(lines)
    (RESULTS / "lesson2_targets.md").write_text(
        "# PID targets, in simulation\n\nWritten by lesson2_pid.py.\n\n" + table + "\n",
        encoding="utf-8",
    )
    print(table)


if __name__ == "__main__":
    RESULTS.mkdir(exist_ok=True)
    write_table()
    print(f"Largest starting lean it recovers from: {largest_recoverable_lean(Pid(FULL))} degrees")
    plot_side_push()
    plot_build_up()
    record()
