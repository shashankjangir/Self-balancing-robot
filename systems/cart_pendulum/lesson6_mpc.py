"""Lesson 6: balance with MPC near the limits, compared with LQR. Writes to results/."""

import time

import matplotlib.pyplot as plt
import numpy as np

import cart_pendulum as cp
import drawing
from drawing import CART, FORCE, INK, MUTED, OTHER, POLE, style
from lqr import Lqr
from mpc import STEP, Limits, Mpc
from trials import Noise, effort, recovery_time, simulate, target_rows

# (cart position, lean): starts close to the end of the rail, leaning outwards.
OUTWARD = ((0.4, 25), (0.6, 20), (0.75, 10), (0.8, 5))
FURTHEST_START = (0.75, 10)


class Watched(Mpc):
    """Writes down every plan, and how long it took to find."""

    def reset(self):
        super().reset()
        self.plans, self.seconds = [], []

    def plan(self, state):
        began = time.perf_counter()
        states, forces = super().plan(state)
        self.seconds.append(time.perf_counter() - began)
        self.plans.append(states)
        return states, forces


def plot_rail_end():
    """The same start for LQR and MPC, with some of the plans that MPC made on the way."""
    cart, lean = FURTHEST_START
    watched = Watched()
    fig, axes = plt.subplots(3, 1, figsize=(8, 6.8), sharex=True)
    for name, controller, colours in (
        ("LQR", Lqr(), (OTHER,) * 3),
        ("MPC", watched, (CART, POLE, FORCE)),
    ):
        times, states, forces = simulate(controller, lean, 2.5, cart=cart)
        for ax, values, colour in zip(
            axes, (states[:, 0], np.degrees(states[:, 1]), forces), colours
        ):
            ax.plot(times, values, color=colour, lw=2, label=name)
    for number in range(0, 150, 25):
        plan = watched.plans[number]
        when = number * cp.PERIOD + np.arange(len(plan)) * STEP
        axes[0].plot(when, plan[:, 0], color=INK, lw=1, ls=":", label="" if number else "Its plans")
    axes[0].axhline(Limits.position, color=MUTED, lw=1, ls="--")
    axes[0].text(2.5, Limits.position + 0.02, "MPC's limit", ha="right", fontsize=9, color=MUTED)
    for ax, title, corner in zip(
        axes,
        ("Cart position (metres)", "Pole angle (degrees)", "Force (newtons)"),
        ("center right", "lower right", "upper right"),
    ):
        style(ax, title)
        ax.legend(frameon=False, fontsize=9, labelcolor=INK, loc=corner)
    fig.suptitle(
        f"Starting {cart} m from the centre, leaning {lean}° outwards",
        x=0.012, ha="left", fontsize=12, color=INK,
    )  # fmt: skip
    drawing.finish(fig, "lesson6_rail_end", axes[-1])


def plot_lean_limits():
    """The cart returns from 0.8 m, with three limits on how far the pole may lean."""
    fig, axes = plt.subplots(2, 3, figsize=(10, 4.8), sharex=True, sharey="row")
    for column, lean in enumerate((30, 10, 5)):
        times, states, _ = simulate(Mpc(Limits(lean=lean)), 0, 6, cart=0.8)
        axes[0, column].plot(times, states[:, 0], color=CART, lw=1.8)
        axes[1, column].plot(times, np.degrees(states[:, 1]), color=POLE, lw=1.8)
        if lean < 30:
            for side in (-lean, lean):
                axes[1, column].axhline(side, color=MUTED, lw=1, ls="--")
        style(axes[0, column])
        style(axes[1, column])
        axes[0, column].set_title(f"Lean limit {lean}°", loc="left", fontsize=11, color=INK)
        axes[1, column].set_xlabel("Time (seconds)", fontsize=9, color=MUTED)
    axes[0, 0].set_ylabel("Cart position (metres)", fontsize=9, color=MUTED)
    axes[1, 0].set_ylabel("Pole angle (degrees)", fontsize=9, color=MUTED)
    drawing.finish(fig, "lesson6_lean_limits", axes[1, 1])


def largest_catch(controller):
    """The largest whole-degree lean caught without the cart hitting the end of the rail."""
    lean = 30  # both controllers catch this one
    while lean < 90:
        _, states, _ = simulate(controller, lean, 4)
        upright = np.abs(states[-1000:, 1]).max() < np.radians(1)
        if not upright or np.abs(states[:, 0]).max() >= 1:
            break
        lean += 1
    return lean - 1


def outward_rows():
    rows = []
    for cart, lean in OUTWARD:
        furthest = [
            np.abs(simulate(c, lean, 4, cart=cart)[1][:, 0]).max() for c in (Lqr(), Mpc())
        ]
        rows.append([f"{cart} m, {lean}°"] + [f"{x:.3f} m" for x in furthest])
    return rows


def horizon_rows():
    rows = []
    for horizon in (0.02, 0.1, 0.2, 0.5, 1.0):
        controller = Watched(horizon=horizon)
        lean = largest_catch(controller)
        _, states, _ = simulate(controller, FURTHEST_START[1], 4, cart=FURTHEST_START[0])
        typical, slowest = np.median(controller.seconds) * 1000, max(controller.seconds) * 1000
        rows.append([
            f"{horizon} s", f"{lean}°", f"{np.abs(states[:, 0]).max():.3f} m",
            f"{typical:.2f} ms", f"{slowest:.1f} ms",
        ])  # fmt: skip
    return rows


def write_tables():
    lqr, mpc = Lqr(), Mpc()
    targets = [
        [p[0], p[1], p[2], q[2], drawing.verdict(q[3])]
        for p, q in zip(target_rows(lqr), target_rows(mpc))
    ]
    both = (lqr, mpc)
    pushed = [simulate(c, 0, 20, side_push=1)[1][-1, 0] for c in both]
    noisy = [recovery_time(c, noise=Noise()) for c in both]
    extra = [
        ["Largest lean caught without hitting the rail end"] + [f"{largest_catch(c)}°" for c in both],
        ["Effort to recover from 10°"] + [f"{effort(simulate(c, 10, 10)[2]):.1f} N²·s" for c in both],
        ["Off centre under a steady 1 N push"] + [f"{abs(x):.3f} m" for x in pushed],
        ["Recovery with lesson 4's sensor noise"]
        + [f"{t:.2f} s" if np.isfinite(t) else "Not in 10 s" for t in noisy],
    ]
    drawing.write_results(
        "lesson6_targets", "MPC compared with LQR",
        drawing.table(["Target", "Required", "LQR", "MPC", "MPC result"], targets),
        drawing.table(["Other measurements", "LQR", "MPC"], extra),
        "Furthest the cart gets from the centre. MPC was told to stay within 0.9 m.",
        drawing.table(["Start: position, outward lean", "LQR", "MPC"], outward_rows()),
        f"How far ahead MPC plans. The third column starts at {FURTHEST_START[0]} m, leaning "
        f"{FURTHEST_START[1]}° outwards. Times are from one PC and change from run to run.",
        drawing.table(["Look-ahead", "Largest lean caught", "Furthest cart", "Typical plan",
                       "Slowest plan"], horizon_rows()),
    )  # fmt: skip


if __name__ == "__main__":
    write_tables()
    plot_rail_end()
    plot_lean_limits()
    drawing.record(simulate(Mpc(), 36, 4)[1], "lesson6_mpc")
