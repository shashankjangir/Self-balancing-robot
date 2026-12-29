"""All eight lessons: `python lessons_ballbot.py 3` runs lesson 3, without a number all of them.

Writes tables, plots and videos to results/.
"""

import sys
import time
from multiprocessing import Pool

import numpy as np

from ballbot import (MOVES, RESULTS, WHEEL_ANGLE, WHEEL_RADIUS, Ballbot, Gains, Pid, follow, leaning,
                     planning, tilt, wheel_torques)  # fmt: skip
from control import Controller, Differences, KalmanFilter, Law, Lqr, Mpc
from figures import (BLUE, GREEN, GRID, INK, MUTED, ORANGE, OTHER, PURPLE, legend, plt, record, save,
                     style, table, verdict, write_results)  # fmt: skip
from learning import Learned, Policy
from plant import settled_after, simulate

DIRECTIONS = (0, 30, 45, 90, 135, 200, 270, 330)  # degrees round from +x
ALONG = np.eye(8)[0]  # 1 m along x
ACROSS = (np.eye(8)[0] + np.eye(8)[1]) / np.sqrt(2)  # 1 m diagonally
POLICY = RESULTS / "policy_balance.npz"
SEEDS = range(20)
PUSH = 5.0  # N


class Coast(Law):
    """The same torque all the time."""

    def __init__(self, torque=(0, 0)):
        self.torque = np.array(torque, dtype=float)

    def push(self, state, goal):
        return self.torque


def controllers(plant, estimator=None):
    laws = {"PID": Pid(plant), "LQR": Lqr(plant), "MPC": Mpc(plant)}
    if POLICY.exists():
        laws["Learned"] = Learned(plant, Policy.load(plant, POLICY))
    return {k: Controller(plant, law, estimator and estimator(plant)) for k, law in laws.items()}


# The tests that every method takes.


def upright_after(times, states):
    """Seconds until the body stays within 1 degree of upright, whichever way it leans."""
    return settled_after(times, tilt(states)[:, None], {0: np.radians(1)})


def recovery(plant, controller, direction, seconds=4.0, **options):
    times, states, _ = simulate(plant, controller, leaning(5, direction), seconds, **options)
    return upright_after(times, states)


def slowest_recovery(plant, controller, **options):
    return max(recovery(plant, controller, d, **options) for d in DIRECTIONS)


def furthest(plant, controller, direction, seconds=30.0, **options):
    _, states, _ = simulate(plant, controller, leaning(1, direction), seconds, **options)
    return np.hypot(states[:, 0], states[:, 1]).max()


def largest_lean(plant, controller, direction=0):
    lean = 5
    while lean < 40:
        _, states, _ = simulate(plant, controller, leaning(lean + 1, direction), 4)
        if tilt(states[-500:]).max() > np.radians(1):
            break
        lean += 1
    return lean


def move(plant, law, end, saved=False, seconds=6.0, **options):
    """Go to `end`. Returns when it arrived for good, the most lean, the states and the inputs.

    A saved plan has the end built in. The others are simply given a new target.
    """
    goal = None if saved else (lambda _: end)
    controller = Controller(plant, law, options.pop("estimator", None))
    times, states, inputs = simulate(plant, controller, np.zeros(8), seconds, goal=goal, **options)
    away = np.hypot(*(states[:, :2] - end[:2]).T)
    arrived = settled_after(times, np.column_stack([away, tilt(states)]), {0: 0.05, 1: np.radians(1)})
    return arrived, np.degrees(tilt(states).max()), states, inputs


def steady_push(time_, model, data):
    data.body("body").xfrc_applied[0] = PUSH


def effort(inputs):
    return (inputs**2).sum() * 0.001


def seconds_or(value, otherwise="never"):
    return f"{value:.2f} s" if np.isfinite(value) else otherwise


def target_rows(plant, chosen):
    """The two frozen targets, for each controller."""
    slow = [slowest_recovery(plant, c) for c in chosen]
    far = [max(furthest(plant, c, d) for d in (0, 45)) for c in chosen]
    return [
        ["Recover from a 5° lean, slowest of 8 directions", "within 3 s",
         *[f"{seconds_or(t)} ({verdict(t <= 3)})" for t in slow]],
        ["Hold position for 30 s", "within ±0.10 m",
         *[f"±{x:.3f} m ({verdict(x <= 0.1)})" for x in far]],
    ]  # fmt: skip


def gap_to_equations(plant, start, torque, seconds):
    """Largest difference between MuJoCo and the equations, for each number in the state."""
    _, states, _ = simulate(plant, Controller(plant, Coast(torque)), start, seconds)
    return np.abs(states - by_equations(plant, start, torque, len(states))).max(axis=0)


def by_equations(plant, start, torque, count):
    path = [np.asarray(start, dtype=float)]
    for _ in range(count - 1):
        path.append(plant.step(path[-1], np.asarray(torque, dtype=float), 0.001))
    return np.array(path)


# The lessons.


def lesson1():
    plant = Ballbot()
    none = Controller(plant, Coast())
    times, states, _ = simulate(plant, none, leaning(1, 30), 1.6)
    record(plant, states, RESULTS / "lesson1_fall.gif")
    lean = np.degrees(tilt(states))
    falls = [[f"{x}°", f"{times[np.argmax(lean > x)]:.2f} s"] for x in (10, 30, 60)]

    # One planar fall, by MuJoCo and by the equations.
    seconds = 0.6
    times, states, _ = simulate(plant, none, leaning(5), seconds)
    path = by_equations(plant, leaning(5), (0, 0), len(times))
    fig, axes = plt.subplots(2, 1, figsize=(8, 4.6), sharex=True)
    for ax, i, scale, colour, title in (
        (axes[0], 2, 180 / np.pi, ORANGE, "Lean towards x (degrees)"),
        (axes[1], 0, 1, BLUE, "Position x (metres)"),
    ):
        ax.plot(times, states[:, i] * scale, color=colour, lw=4, alpha=0.4, label="MuJoCo")
        ax.plot(times, path[:, i] * scale, color=INK, lw=1.2, ls="--", label="Equations")
        style(ax, title)
        legend(ax)
    save(fig, RESULTS / "lesson1_check.png")

    # How much is lost by treating x and y apart, when it leans between them.
    rows = []
    for degrees in (5, 10, 20, 30, 40):
        gains = []
        for direction in (0, 45):
            start = leaning(degrees, direction)
            _, found, _ = simulate(plant, none, start, 0.1)
            expected = by_equations(plant, start, (0, 0), len(found))[-1]
            gains.append(np.abs(found[-1, 6:8] - expected[6:8]).max() / np.abs(expected[6:8]).max())
        rows.append([f"{degrees}°", *[f"{100 * g:.1f}%" for g in gains]])

    rng = np.random.default_rng(0)
    worst = np.zeros(8)
    for _ in range(200):
        axis = rng.integers(2)
        start, torque = np.zeros(8), np.zeros(2)
        start[axis::2] = rng.uniform(-1, 1, 4) * [1, np.radians(30), 1, 2]
        torque[axis] = rng.uniform(-3, 3)
        worst = np.maximum(worst, gap_to_equations(plant, start, torque, 0.1))
    a, _ = plant.linearise()
    growth = np.linalg.eigvals(a).real.max()
    corner = np.abs(wheel_torques([-3, 3, 0])).max()
    worst_wheel = max(
        np.abs(wheel_torques([3 * np.sqrt(2) * np.cos(t), 3 * np.sqrt(2) * np.sin(t), 0])).max()
        for t in np.linspace(0, 2 * np.pi, 361)
    )
    press = plant.params.body_mass * plant.params.gravity / (3 * np.cos(WHEEL_ANGLE))
    axis_wheel = np.abs(wheel_torques([0, 3, 0])).max()
    write_results(
        RESULTS / "lesson1_model.md", "Ballbot model",
        f"Falling from a lean of 1° grows like e^({growth:.2f} t) and doubles every {np.log(2) / growth:.3f} s.",
        table(["Tilt passes", "Time"], falls),
        "200 random planar starts and torques, 0.1 s each. Largest gaps between MuJoCo and the "
        f"equations: position {worst[:2].max() * 1000:.2f} mm, lean {np.degrees(worst[2:4].max()):.3f}°, "
        f"speed {worst[4:6].max() * 1000:.1f} mm/s, lean rate {np.degrees(worst[6:8].max()):.2f}°/s.",
        "Error of the equations in the lean rate after falling freely for 0.1 s:",
        table(["Starting lean", "Along x", "Halfway between x and y"], rows),
        "What 3 N m on the ball asks from the wheels:",
        table(["Ball torque", "Hardest-working wheel"], [
            ["3 N m towards x or y", f"{axis_wheel:.2f} N m"],
            ["3 N m towards both x and y", f"{corner:.2f} N m"],
            ["the same size, in the worst direction", f"{worst_wheel:.2f} N m"],
        ]),
        f"Each wheel is pressed on the ball with {press:.1f} N when the body is still. "
        f"The force at the rim for the second row is {corner / WHEEL_RADIUS:.1f} N, so the grip must be "
        f"at least {corner / WHEEL_RADIUS / press:.2f} times the pressing force.",
    )  # fmt: skip


def lesson2():
    plant = Ballbot()
    pid = Controller(plant, Pid(plant))
    bare = Gains(lean_d=0, position_p=0, position_i=0, position_d=0)
    steps = (("P on the lean", bare), ("P and D on the lean", Gains(position_p=0, position_i=0, position_d=0)),
             ("With the position loop", Gains()))  # fmt: skip
    fig, axes = plt.subplots(2, 3, figsize=(10, 4.6), sharex=True, sharey="row")
    for column, (name, gains) in enumerate(steps):
        times, states, _ = simulate(plant, Controller(plant, Pid(plant, gains)), leaning(5, 30), 4)
        for i, colour, label in ((2, ORANGE, "Towards x"), (3, PURPLE, "Towards y")):
            axes[0, column].plot(times, np.degrees(states[:, i]), color=colour, lw=1.8, label=label)
        for i, colour, label in ((0, BLUE, "x"), (1, GREEN, "y")):
            axes[1, column].plot(times, states[:, i], color=colour, lw=1.8, label=label)
        style(axes[0, column], name)
        style(axes[1, column])
    axes[0, 0].set_ylim(-25, 25)
    axes[1, 0].set_ylim(-1.5, 1.5)
    axes[0, 0].set_ylabel("Lean (degrees)", fontsize=9, color=MUTED)
    axes[1, 0].set_ylabel("Position (metres)", fontsize=9, color=MUTED)
    legend(axes[0, 2])
    legend(axes[1, 2])
    save(fig, RESULTS / "lesson2_build_up.png")

    # Seen from above.
    fig, ax = plt.subplots(figsize=(5, 5))
    for direction in DIRECTIONS:
        _, states, _ = simulate(plant, pid, leaning(5, direction), 6)
        ax.plot(states[:, 0], states[:, 1], color=BLUE, lw=1.6)
        ax.annotate(f"{direction}°", states[np.hypot(states[:, 0], states[:, 1]).argmax(), :2] * 1.1,
                    ha="center", va="center", fontsize=9, color=MUTED)  # fmt: skip
    style(ax, "Path of the ball from above, for 8 directions of lean")
    ax.set_aspect("equal")
    ax.set_xticks([-0.1, -0.05, 0, 0.05, 0.1])
    ax.set_ylabel("y (metres)", fontsize=9, color=MUTED)
    save(fig, RESULTS / "lesson2_paths.png", "x (metres)")

    _, states, _ = simulate(plant, pid, leaning(12, 40), 4)
    record(plant, states[:2800], RESULTS / "lesson2_pid.gif", every=2)
    pushed = [
        simulate(plant, Controller(plant, Pid(plant, g)), np.zeros(8), 30, disturb=steady_push)[1][-1, 0]
        for g in (Gains(position_i=0), Gains())
    ]
    each = [[f"{d}°", seconds_or(recovery(plant, pid, d))] for d in DIRECTIONS]
    write_results(
        RESULTS / "lesson2_targets.md", "PID on the ballbot",
        table(["Target", "Required", "PID"], target_rows(plant, [pid])),
        table(["Lean towards", "Recovers from 5° in"], each),
        f"Largest lean recovered: {largest_lean(plant, pid)}° along x, {largest_lean(plant, pid, 45)}° diagonally.",
        f"Off centre after 30 s of a steady {PUSH:g} N push: {pushed[0]:.3f} m without the I term, {pushed[1]:.3f} m with it.",
    )  # fmt: skip


def lesson3():
    plant = Ballbot()
    both = controllers(plant)
    pid, lqr = both["PID"], both["LQR"]
    fig, axes = plt.subplots(3, 1, figsize=(8, 6.4), sharex=True)
    runs = [simulate(plant, c, leaning(5), 4) for c in (pid, lqr)]
    for (times, states, inputs), name in zip(runs, ("PID", "LQR")):
        for ax, values, colour in zip(axes, (np.degrees(states[:, 2]), states[:, 0], inputs[:, 0]), (ORANGE, BLUE, GREEN)):
            ax.plot(times, values, color=OTHER if name == "PID" else colour, lw=2, label=name)
    for ax, title in zip(axes, ("Lean towards x (degrees)", "Position x (metres)", "Torque towards x (N m)")):
        style(ax, title)
        legend(ax)
    save(fig, RESULTS / "lesson3_comparison.png")

    # The largest lean that is caught, in every direction.
    around = np.arange(0, 91, 15)
    caught = {n: [largest_lean(plant, c, d) for d in around] for n, c in (("PID", pid), ("LQR", lqr))}
    fig, ax = plt.subplots(figsize=(6, 4.2))
    for name, colour in (("PID", OTHER), ("LQR", ORANGE)):
        ax.plot(around, caught[name], "o-", color=colour, lw=2, label=name)
    style(ax, "Largest lean caught (whole degrees)")
    ax.set_xticks(around)
    ax.set_ylim(0, None)
    legend(ax, loc="lower right")
    save(fig, RESULTS / "lesson3_directions.png", "Direction of the lean (degrees, 0 is x and 90 is y)")

    # Nobody controls which way it faces. Start it turning.
    def turn(time_, model, data):
        if time_ == 0:
            data.qvel[5] = 2.0
        faces.append((np.arctan2(2 * data.qpos[3] * data.qpos[6], 1 - 2 * data.qpos[6] ** 2), data.qvel[5]))

    faces = []
    times, states, _ = simulate(plant, lqr, leaning(5, 30), 20, disturb=turn)
    turned, spin = np.degrees(np.unwrap(np.array(faces)[:, 0])), np.array(faces)[:, 1]
    slow = times[np.argmax(np.abs(spin) < 0.1)]

    gains = lqr.law.gains
    names = ["x", "y", "lean x", "lean y", "x speed", "y speed", "lean x rate", "lean y rate"]
    pushed = [simulate(plant, c, np.zeros(8), 30, disturb=steady_push)[1][-1, 0] for c in (pid, lqr)]
    wheels = [np.abs([wheel_torques([-b, a, 0]) for a, b in simulate(plant, c, leaning(5, 45), 3)[2][::4]]).max()
              for c in (pid, lqr)]  # fmt: skip
    write_results(
        RESULTS / "lesson3_targets.md", "LQR compared with PID",
        table(["Target", "Required", "PID", "LQR"], target_rows(plant, [pid, lqr])),
        table(["Other measurements", "PID", "LQR"], [
            ["Largest lean caught along x", *[f"{caught[n][0]}°" for n in caught]],
            ["Largest lean caught diagonally", *[f"{caught[n][3]}°" for n in caught]],
            [f"Off centre after 30 s of a steady {PUSH:g} N push", *[f"{abs(x):.3f} m" for x in pushed]],
            ["Effort for one 5° recovery (torque squared, added over time)", *[f"{effort(r[2]):.2f} N²·m²·s" for r in runs]],
            ["Most torque of one wheel's motor, 5° diagonal", *[f"{w:.2f} N m" for w in wheels]],
        ]),
        "LQR's gains. Each row makes one torque.",
        table(["", *names], [[n, *[f"{v:.2f}" for v in np.where(abs(row) < 1e-6, 0, row)]]
                             for n, row in zip(("towards x", "towards y"), gains)]),
        f"Set turning at 2 rad/s while recovering from 5°: upright after {seconds_or(upright_after(times, states))}, "
        f"below 0.1 rad/s after {slow:.1f} s, having turned {turned[-1]:.0f}° in 20 s.",
    )  # fmt: skip


def lesson4():
    plant = Ballbot()
    raw, filtered = controllers(plant), controllers(plant, KalmanFilter)
    cases = [
        ("PID, no filter", raw["PID"], 1), ("LQR, no filter", raw["LQR"], 1),
        ("PID and Kalman filter", filtered["PID"], 1), ("LQR and Kalman filter", filtered["LQR"], 1),
        ("LQR and Kalman filter", filtered["LQR"], 5),
    ]  # fmt: skip
    rows = []
    for name, controller, noise in cases:
        slow = [recovery(plant, controller, 18 * s, noise=noise, seed=s) for s in SEEDS]
        row = [name, f"{noise} × usual", f"{sum(t <= 3 for t in slow)} of {len(slow)}",
               seconds_or(max(slow), "not in 4 s")]
        if noise == 1:  # 30 s takes a while, so the last case is only tested on recovery
            far = [furthest(plant, controller, 18 * s, noise=noise, seed=s) for s in SEEDS]
            row += [f"{sum(x <= 0.1 for x in far)} of {len(far)}",
                    f"±{max(far):.3f} m" if max(far) < 1 else "over 1 m"]
        rows.append(row if noise == 1 else [*row, "not tested", "not tested"])  # fmt: skip

    class Watched(KalmanFilter):
        def update(self, measured, inputs):
            seen.append(super().update(measured, inputs))
            differences.append(simple.update(measured, inputs))
            return seen[-1]

    seen, differences = [], []
    simple = Differences(plant)
    watched = Controller(plant, Lqr(plant), Watched(plant))
    times, states, inputs = simulate(plant, watched, leaning(5, 30), 3, noise=1)
    truth, seen, differences = states[::4], np.array(seen)[: len(states[::4])], np.array(differences)
    late = slice(50, None)
    errors = [
        [name, *[f"{np.sqrt(np.mean((found[late, i] - truth[late, i]) ** 2)) * scale:{form}} {unit}"
                 for i, scale, form, unit in ((0, 1000, ".1f", "mm"), (2, 180 / np.pi, ".2f", "°"),
                                              (4, 1, ".3f", "m/s"), (6, 180 / np.pi, ".2f", "°/s"))]]
        for name, found in (("Sensors and differences", differences), ("Kalman filter", seen))
    ]  # fmt: skip
    fig, axes = plt.subplots(2, 1, figsize=(8, 5), sharex=True)
    for ax, i, scale, colour, title in (
        (axes[0], 4, 1, BLUE, "Speed along x (metres per second)"),
        (axes[1], 2, 180 / np.pi, ORANGE, "Lean towards x (degrees)"),
    ):
        ax.plot(times[::4], differences[:, i] * scale, color=GRID, lw=1, label="From the sensors")
        ax.plot(times[::4], seen[:, i] * scale, color=colour, lw=1.8, label="Kalman filter")
        ax.plot(times, states[:, i] * scale, color=INK, lw=1, ls="--", label="Truth")
        style(ax, title)
        legend(ax, loc="upper right", ncols=3)
    save(fig, RESULTS / "lesson4_estimates.png")
    write_results(
        RESULTS / "lesson4_targets.md", "Noisy sensors, with and without a Kalman filter",
        f"{len(SEEDS)} runs with different random noise, each leaning in a different direction.",
        table(["Controller", "Noise", "Recovers within 3 s", "Slowest", "Holds within ±0.10 m", "Furthest"], rows),
        "Typical error of each estimate (root mean square):",
        table(["", "Position", "Lean", "Speed", "Lean rate"], errors),
    )  # fmt: skip


def lesson5():
    plant = Ballbot()
    ends = dict(zip(MOVES, (ALONG, ACROSS)))
    times = np.arange(6001) * 0.001
    fig, axes = plt.subplots(3, 2, figsize=(10, 6.6), sharex=True, sharey="row")
    rows = []
    for column, name in enumerate(MOVES):
        planned = planning.load(RESULTS / f"{name}_plan.csv", plant)
        arrived, lean, states, inputs = move(plant, follow(plant, name), ends[name], saved=True)
        for row, i, scale, colours in ((0, 0, 1, (BLUE, GREEN)), (1, 2, 180 / np.pi, (ORANGE, PURPLE))):
            for k, colour in enumerate(colours):
                axes[row, column].plot(times[:3500], states[:3500, i + k] * scale, color=colour, lw=2, label="xy"[k])
                axes[row, column].plot(planned[0], planned[1][i + k] * scale, color=INK, lw=1, ls=":")
        for k, colour in enumerate((GREEN, OTHER)):
            axes[2, column].plot(times[:3500], inputs[:3500, k], color=colour, lw=2, label="xy"[k])
        for ax, title in zip(axes[:, column], ("Position (metres)", "Lean (degrees)", "Torque (N m)")):
            style(ax, f"{title}, {'along x' if column == 0 else 'diagonal'}")
            legend(ax)
        if name == "diagonal":
            record(plant, states[:3200], RESULTS / "lesson5_move.gif", every=2)
        rows.append([f"Saved plan, {name}", seconds_or(arrived), f"{lean:.1f}°", f"{np.abs(inputs).max():.2f} N m",
                     f"{effort(inputs):.1f} N²·m²·s"])  # fmt: skip
    save(fig, RESULTS / "lesson5_moves.png")

    for direction, end in (("along x", ALONG), ("diagonal", ACROSS)):
        for name, controller in controllers(plant).items():
            arrived, lean, states, inputs = move(plant, controller.law, end)
            fell = lean > 45
            rows.append([f"{name}, target moved 1 m {direction}", "falls" if fell else seconds_or(arrived, "not in 6 s"),
                         "falls" if fell else f"{lean:.1f}°", f"{np.abs(inputs).max():.2f} N m",
                         "-" if fell else f"{effort(inputs):.1f} N²·m²·s"])  # fmt: skip

    blind = follow(plant)
    blind.feedback = False
    _, lean, *_ = move(plant, blind, ALONG, saved=True)
    others = [["The torques alone, without feedback", "falls" if lean > 45 else f"{lean:.1f}°"]]
    heavy = Ballbot(Ballbot.Params(body_mass=11, com_height=0.44))
    options = {"With usual sensor noise and a Kalman filter": dict(noise=1, estimator=KalmanFilter(plant)),
               "Body 2 kg heavier and centre of mass 4 cm higher than planned": dict(world=heavy)}  # fmt: skip
    for what, how in options.items():
        others.append([what, seconds_or(move(plant, follow(plant), ALONG, saved=True, **how)[0], "not in 6 s")])

    laps = []
    for radius, period in ((0.3, 8), (0.5, 8), (0.5, 5)):
        row = [f"{radius} m, {period} s per lap"]
        for keep in ([1, 1, 0, 0, 0, 0, 0, 0], np.ones(8)):
            _, states, _ = simulate(plant, Controller(plant, Lqr(plant)), plant.circle(0, radius, period), 2 * period,
                                    goal=lambda t: plant.circle(t, radius, period) * keep)  # fmt: skip
            wanted = np.array([plant.circle(0.001 * i, radius, period)[:2] for i in range(len(states))])
            away = np.hypot(*(states[:, :2] - wanted).T)[1000 * period :]
            row.append(f"{1000 * np.sqrt(np.mean(away**2)):.0f} mm")
        laps.append(row)
    write_results(
        RESULTS / "lesson5_targets.md", "Moving 1 m and stopping",
        "Arrived: within 5 cm of the end and within 1° of upright, for good. No target was set for this in the plan.",
        table(["Method", "Arrived after", "Most lean", "Most torque on one axis", "Effort"], rows),
        table(["The plan along x, followed under other conditions", "Arrived after"], others),
        "LQR on a circle: typical distance from the target on the second lap.",
        table(["Circle", "Told the position only", "Told position, speed and lean"], laps),
    )  # fmt: skip


def lesson6():
    plant = Ballbot()
    both = controllers(plant)
    lqr, mpc = both["LQR"], both["MPC"]
    leans = {k: v for k, v in plant.state_limits.items()}
    speeds = {4: 0.8, 5: 0.8}

    fig, axes = plt.subplots(2, 3, figsize=(10, 4.8), sharex=True, sharey="row")
    rows = []
    for column, degrees in enumerate((12, 8, 5)):
        law = Mpc(plant, {2: np.radians(degrees), 3: np.radians(degrees)})
        arrived, lean, states, _ = move(plant, law, ALONG)
        rows.append([f"{degrees}°", f"{lean:.1f}°", seconds_or(arrived, "not in 6 s"), f"{states[:, 4].max():.2f} m/s"])
        times = np.arange(len(states)) * 0.001
        axes[0, column].plot(times, states[:, 0], color=BLUE, lw=1.8)
        axes[1, column].plot(times, np.degrees(states[:, 2]), color=ORANGE, lw=1.8)
        for side in (-degrees, degrees):
            axes[1, column].axhline(side, color=MUTED, lw=1, ls="--")
        style(axes[0, column], f"Lean limit {degrees}°")
        style(axes[1, column])
    axes[0, 0].set_ylabel("Position x (metres)", fontsize=9, color=MUTED)
    axes[1, 0].set_ylabel("Lean (degrees)", fontsize=9, color=MUTED)
    save(fig, RESULTS / "lesson6_lean_limits.png")

    fig, axes = plt.subplots(2, 1, figsize=(8, 4.8), sharex=True)
    trap = []
    for horizon, colour in ((0.5, OTHER), (1.0, PURPLE), (1.5, BLUE)):
        arrived, _, states, _ = move(plant, Mpc(plant, {**leans, **speeds}, horizon=horizon), ALONG)
        trap.append([f"{horizon} s", f"{states[:, 4].max():.2f} m/s", f"{states[:, 0].max():.2f} m", seconds_or(arrived, "not in 6 s")])
        times = np.arange(len(states)) * 0.001
        for ax, i in zip(axes, (4, 0)):
            ax.plot(times, states[:, i], color=colour, lw=2, label=f"Looks {horizon} s ahead")
    axes[0].axhline(0.8, color=MUTED, lw=1, ls="--")
    axes[1].axhline(1, color=MUTED, lw=1, ls="--")
    for ax, title in zip(axes, ("Speed along x (m/s). Dashed: the limit", "Position x (metres). Dashed: the target")):
        style(ax, title)
        legend(ax)
    save(fig, RESULTS / "lesson6_speed_limit.png")

    timing = []
    for horizon in (0.1, 0.5, 1.0):
        law, taken = Mpc(plant, horizon=horizon), []
        for state in simulate(plant, Controller(plant, law), leaning(12, 30), 2)[1][::4]:
            began = time.perf_counter()
            law.plan(state, np.zeros(8))
            taken.append(time.perf_counter() - began)
        timing.append([f"{horizon} s", f"{len(law.answer.x)}", f"{1000 * np.median(taken):.2f} ms", f"{1000 * max(taken):.1f} ms"])
    write_results(
        RESULTS / "lesson6_targets.md", "MPC compared with LQR",
        table(["Target", "Required", "LQR", "MPC"], target_rows(plant, [lqr, mpc])),
        table(["Largest lean caught", "LQR", "MPC"], [
            [name, *[f"{largest_lean(plant, c, d)}°" for c in (lqr, mpc)]] for name, d in (("Along x", 0), ("Diagonally", 45))]),
        "The target jumps 1 m along x, with three lean limits:",
        table(["Lean limit", "Most lean", "Arrived after", "Top speed"], rows),
        "The same with a 12° lean limit and a speed limit of 0.8 m/s:",
        table(["Look-ahead", "Top speed", "Furthest along x", "Arrived after"], trap),
        "Times are from one PC and change from run to run.",
        table(["Look-ahead", "Unknowns", "Typical plan", "Slowest plan"], timing),
    )  # fmt: skip


def lesson7():
    plant = Ballbot()
    if not POLICY.exists():
        print("Lesson 7: Not trained yet")
        text = "Not trained yet, so there are no results. Train it on the dashboard, then run this again."
    else:
        learned = controllers(plant)["Learned"]
        text = table(["Target", "Required", "Learned"], target_rows(plant, [learned]))
    write_results(RESULTS / "lesson7_targets.md", "Learned control", text)


def lesson8():
    plant = Ballbot()
    chosen, filtered = controllers(plant), controllers(plant, KalmanFilter)
    names = ["PID", "LQR", "MPC", "Learned"]

    def row(test, required, measure, kind=chosen):
        return [test, required, *[measure(kind[n]) if n in kind else "Not trained yet" for n in names]]

    def moved(controller, end):
        arrived, lean, *_ = move(plant, controller.law, end)
        return "falls" if lean > 45 else seconds_or(arrived, "not in 6 s")

    def noisy(controller):
        times = [recovery(plant, controller, 18 * s, noise=1, seed=s) for s in SEEDS]
        return f"{sum(t <= 3 for t in times)} of {len(times)}"

    def pushed(controller):
        return f"{abs(simulate(plant, controller, np.zeros(8), 30, disturb=steady_push)[1][-1, 0]):.3f} m"

    heavy = Ballbot(Ballbot.Params(body_mass=14, com_height=0.5))
    present = [chosen[n] for n in names if n in chosen]
    targets = [r + ["Not trained yet"] * (6 - len(r)) for r in target_rows(plant, present)]
    rows = [
        *targets,
        row("Recoveries within 3 s with sensor noise and filter", "20 of 20", noisy, filtered),
        row("Largest lean caught along x", "-", lambda c: f"{largest_lean(plant, c)}°"),
        row("Largest lean caught diagonally", "-", lambda c: f"{largest_lean(plant, c, 45)}°"),
        row("Target moved 1 m along x: arrives after", "-", lambda c: moved(c, ALONG)),
        row("Target moved 1 m diagonally: arrives after", "-", lambda c: moved(c, ACROSS)),
        row(f"Off centre after 30 s of a steady {PUSH:g} N push", "-", pushed),
        row("5° recovery, body 14 kg instead of 9 and 10 cm higher", "-",
            lambda c: seconds_or(slowest_recovery(plant, c, world=heavy))),
    ]  # fmt: skip
    plans = [f"{name}: {seconds_or(move(plant, follow(plant, name), end, saved=True)[0])}"
             for name, end in zip(MOVES, (ALONG, ACROSS))]  # fmt: skip
    write_results(
        RESULTS / "lesson8_all_methods.md", "Every method on the same tests",
        table(["Test", "Required", *names], rows),
        "The saved plans, followed with feedback, arrive after: " + ", ".join(plans) + ".",
    )  # fmt: skip


LESSONS = (lesson1, lesson2, lesson3, lesson4, lesson5, lesson6, lesson7, lesson8)


def run(number):
    LESSONS[number - 1]()


if __name__ == "__main__":
    RESULTS.mkdir(exist_ok=True)
    if len(sys.argv) > 1:
        run(int(sys.argv[1]))
    else:
        with Pool(2) as pool:  # the longest first
            pool.map(run, (4, 8, 5, 3, 6, 2, 1, 7), chunksize=1)
