"""Runs the two-wheel robot's lessons and writes plots, tables and GIFs to results/.

python lessons_two_wheel_robot.py      every lesson
python lessons_two_wheel_robot.py 3    only lesson 3
"""

import sys
import time
from dataclasses import replace
from multiprocessing import Pool
from pathlib import Path

import matplotlib.pyplot as plt
import mujoco
import numpy as np

sys.path.append(str(Path(__file__).parents[2] / "common"))
import figures  # noqa: E402
from control import Controller, Differences, KalmanFilter, Law, Lqr, Mpc  # noqa: E402
from cpp_controller import CppController  # noqa: E402
from figures import BLUE, GREEN, INK, MUTED, ORANGE, OTHER, PURPLE, verdict  # noqa: E402
from learning import Learned, Policy  # noqa: E402
from plant import simulate  # noqa: E402
from robot_trials import (  # noqa: E402
    HOLD, PERFECT, PITCH_ERROR, REAL, ROBOT, TILT, arrival, largest_lean, largest_push, leaning,
    push, roll, stand, stood, with_filter,
)  # fmt: skip
from two_wheel_robot import (  # noqa: E402
    GEAR, RADIUS, RESULTS, Complementary, Params, Pid, TwoWheelRobot, planned_move,
)  # fmt: skip

IDEAL = {"world": PERFECT}


def bare(law):
    return Controller(ROBOT, law)


def seconds(value):
    return f"{value:.2f} s" if np.isfinite(value) else "never"


def plot_runs(path, runs, title, goal=None, legends=("best",) * 3):
    """Distance, lean and volts of several runs. runs: [(name, colours, (times, states, inputs))]"""
    fig, axes = plt.subplots(3, 1, figsize=(8, 6.6), sharex=True)
    for name, colours, (times, states, inputs) in runs:
        rows = states[:, 0], np.degrees(states[:, 1]), inputs[:, 0]
        for ax, values, colour in zip(axes, rows, colours):
            ax.plot(times, values, color=colour, lw=1.8, label=name)
    if goal is not None:
        axes[0].axhline(goal, color=MUTED, lw=1, ls="--")
    names = "Distance rolled (metres)", "Lean (degrees)", "Forward volts"
    for ax, name, spot in zip(axes, names, legends):
        figures.style(ax, name)
        figures.legend(ax, loc=spot)
    fig.suptitle(title, x=0.012, ha="left", fontsize=12, color=INK)
    figures.save(fig, RESULTS / path)


COLOURS, GREY = (BLUE, ORANGE, GREEN), (OTHER,) * 3


def lesson_1():
    class Off(Law):
        def push(self, state, goal):
            return np.zeros(2)

    times, states, inputs = simulate(ROBOT, bare(Off()), leaning(1), 1.2, **IDEAL)
    state, own = np.array(leaning(1)), []
    for _ in times:
        own.append(state)
        state = ROBOT.step(state, np.zeros(2), 0.001)
    own = np.array(own)
    landed = np.flatnonzero(np.degrees(states[:, 1]) > 85)[0]
    fig, axes = plt.subplots(2, 1, figsize=(8, 5), sharex=True)
    for ax, i, unit, colour, name in (
        (axes[0], 1, np.degrees(1), ORANGE, "Lean (degrees)"),
        (axes[1], 0, 1, BLUE, "Distance rolled (metres)"),
    ):
        ax.plot(times[:landed], unit * states[:landed, i], color=colour, lw=3, label="MuJoCo")
        ax.plot(times[:landed], unit * own[:landed, i], color=INK, lw=1.2, ls="--", label="Equations")
        figures.style(ax, name)
        figures.legend(ax)
    figures.save(fig, RESULTS / "lesson1_fall.png")
    figures.record(ROBOT, states, RESULTS / "lesson1_fall.gif")

    passed = [f"{times[np.flatnonzero(np.degrees(states[:, 1]) > a)[0]]:.2f} s" for a in (10, 30, 85)]
    thirty = np.flatnonzero(np.degrees(states[:, 1]) > 30)[0]
    gap = np.abs(states[: thirty + 1] - own[: thirty + 1]).max(axis=0)
    a, b = ROBOT.linearise()
    fastest = np.linalg.eigvals(a).real.max()
    p, free = ROBOT.params, lambda v: v * ROBOT.params.torque_per_volt / ROBOT.params.torque_per_speed
    motor = [
        [f"{v} V", f"{v * p.torque_per_volt:.3f} N·m", f"{free(v) * 30 / np.pi:.0f} rpm", f"{free(v) * RADIUS:.2f} m/s"]
        for v in (12, 8.4, 7.4, 6.6)
    ]
    figures.write_results(
        RESULTS / "lesson1_model.md", "The model",
        f"Lean grows like exp({fastest:.2f} t), doubling every {np.log(2) / fastest:.3f} s.",
        figures.table(["Falling from 1°: passes", "10°", "30°", "85°"], [["Time", *passed]]),
        f"Largest gaps between MuJoCo and the equations up to 30°: {gap[0] * 1000:.2f} mm, "
        f"{np.degrees(gap[1]):.3f}°, {gap[3] * 1000:.2f} mm/s, {np.degrees(gap[4]):.2f}°/s.",
        f"One volt upright and still: {b[3, 0]:.2f} m/s² forwards and {b[4, 0]:.1f} rad/s² of lean.",
        figures.table(["Motor at", "Stall torque", "Free speed", "Robot's top speed"], motor),
    )


def lesson_2():
    pid = bare(Pid(ROBOT))
    python, robot = Controller(ROBOT, Pid(ROBOT), Complementary(ROBOT)), CppController(ROBOT)
    rows = []
    results = [stand(pid, **IDEAL), stand(python, **REAL), stand(robot, **REAL)]
    for name, required, i, form, most in (
        ("Upright for 30 s", "lean under 30°", 0, "{:.1f}° at most", TILT),
        ("Hold position for 30 s", "within ±0.10 m", 1, "±{:.3f} m", HOLD),
        ("Static pitch error", "at most 2°", 2, "{:.2f}°", PITCH_ERROR),
    ):
        rows.append([name, required, *(form.format(r[i]) for r in results), verdict(results[2][i] <= most)])

    cutoffs = []
    for size in (0.6, 1.0, -0.6, -1.0):
        states_seen = []
        act = robot.act

        def watched(measured, goal=None):
            inputs = act(measured, goal)
            states_seen.append((robot.out.state, robot.out.pitch))
            return inputs

        robot.act = watched
        times, states, inputs = simulate(ROBOT, robot, leaning(0), 4, disturb=push(size), **REAL)
        del robot.act
        off = next(k for k, (state, _) in enumerate(states_seen) if state == 2)
        late = off * 0.004 - times[np.flatnonzero(np.abs(states[:, 1]) > np.radians(30))[0]]
        silent = not inputs[4 * off :].any()
        cutoffs.append([
            f"{size:+.1f} N·s", f"{abs(np.degrees(states_seen[off][1])):.1f}°",
            f"{abs(np.degrees(states[4 * off, 1])):.1f}°", f"{late * 1000:.0f} ms", "Yes" if silent else "No",
        ])  # fmt: skip

    class Unplugged(CppController):
        def act(self, measured, goal=None):
            self.imu_works = self.steps * 0.004 < 1.0
            return super().act(measured, goal)

    loose = Unplugged(ROBOT)
    times, _, inputs = simulate(ROBOT, loose, leaning(1), 2, **REAL)
    last_sample = 0.996
    quiet = times[np.flatnonzero(inputs.any(axis=1))[-1] + 1] - last_sample

    # The same push for the Python and C++ versions.
    size = 0.15
    runs = [simulate(ROBOT, c, leaning(5), 5, disturb=push(size, 2.0), **REAL) for c in (python, robot)]
    plot_runs("lesson2_push.png", [("Python", GREY, runs[0]), ("C++", COLOURS, runs[1])],
              f"Starting with a 5° lean, then a push of {size} N·s at 2 s")  # fmt: skip
    figures.record(ROBOT, runs[1][1][:4000], RESULTS / "lesson2_pid.gif", every=2)

    asked = []
    for top in (0.10, 0.15, 0.20, 0.25, 0.30):
        law = Pid(ROBOT)
        law.TOP_SPEED = top
        times, states, _ = roll(bare(law), 1.0, 16, **IDEAL)
        reached = np.abs(states[: np.flatnonzero(np.abs(states[:, 1]) > 0.5)[0] if not stood(states) else None, 3])
        asked.append([f"{top:.2f} m/s", f"{reached.max():.2f} m/s", seconds(arrival(times, states, 1)),
                      "Stays up" if stood(states) else "Falls"])  # fmt: skip
    figures.write_results(
        RESULTS / "lesson2_targets.md", "PID, in Python and in C++",
        "Start: 5° lean. Real sensors have noise, a 1° accelerometer bias and a 0.5°/s gyro bias.",
        figures.table(["Target", "Required", "PID, perfect sensors", "PID, real sensors",
                       "C++, real sensors", "C++ result"], rows),
        figures.table(["Knocked over by", "Its own estimate at cut-off", "True lean then",
                       "After truly passing 30°", "Motors stay off"], cutoffs),
        f"IMU unplugged: the motors are off {quiet * 1000:.0f} ms after the last sample. {loose.status}.",
        "Asked to go 1 m, with different top speeds for the position loop (perfect sensors).",
        figures.table(["Allowed to ask for", "Fastest it went", "There within 5 cm", "Result"], asked),
        figures.table(["", "Python", "C++"], [
            ["Largest lean caught", f"{largest_lean(python, **REAL)}°", f"{largest_lean(robot, **REAL)}°"],
            ["Largest push survived", f"{largest_push(python, **REAL):.2f} N·s", f"{largest_push(robot, **REAL):.2f} N·s"],
        ]),
    )  # fmt: skip


def steady(newtons):
    def disturb(_time, model, data):
        data.xfrc_applied[model.body("body").id, 0] = newtons

    return disturb


def lesson_3():
    pid, lqr = bare(Pid(ROBOT)), bare(Lqr(ROBOT))
    both = (pid, lqr)
    results = [stand(c, **IDEAL) for c in both]
    rows = [
        ["Upright for 30 s", "lean under 30°", *(f"{r[0]:.1f}° at most" for r in results), verdict(results[1][0] < TILT)],
        ["Hold position for 30 s", "within ±0.10 m", *(f"±{r[1]:.3f} m" for r in results), verdict(results[1][1] <= HOLD)],
    ]
    pushed = [simulate(ROBOT, c, leaning(0), 15, disturb=steady(0.3), **IDEAL)[1][-1, 0] for c in both]
    effort = [np.sum(simulate(ROBOT, c, leaning(5), 10, **IDEAL)[2] ** 2) * 0.001 for c in both]
    extra = [
        ["Largest starting lean caught", *(f"{largest_lean(c, **IDEAL)}°" for c in both)],
        ["Largest push survived", *(f"{largest_push(c, **IDEAL):.2f} N·s" for c in both)],
        ["Off centre after 15 s of a steady 0.3 N push", *(f"{x:+.3f} m" for x in pushed)],
        ["Effort to recover from 5° (volts squared, added over time)", *(f"{x:.1f} V²·s" for x in effort)],
    ]
    steps = []
    for distance in (0.2, 0.3, 0.4, 0.5):
        states = [roll(c, distance, 8, **IDEAL)[1] for c in both]
        steps.append([f"{distance} m", *("Stays up" if stood(s) else "Falls" for s in states)])
    names = ("Distance", "Lean", "Heading", "Speed", "Lean speed", "Turning speed")
    gains = [[n, f"{-a:.1f}", f"{-b:.2f}"] for n, a, b in zip(names, *lqr.law.gains + 0.0)]
    figures.write_results(
        RESULTS / "lesson3_targets.md", "LQR compared with PID",
        "Perfect sensors. Start: 5° lean.",
        figures.table(["Target", "Required", "PID", "LQR", "LQR result"], rows),
        figures.table(["Other measurements", "PID", "LQR"], extra),
        figures.table(["Asked to jump to", "PID", "LQR"], steps),
        "Volts for each unit of error (metres, radians, seconds).",
        figures.table(["Error in", "Forward volts", "Turn volts"], gains),
    )
    runs = [simulate(ROBOT, c, leaning(8), 4, **IDEAL) for c in both]
    plot_runs("lesson3_comparison.png", [("PID", GREY, runs[0]), ("LQR", COLOURS, runs[1])],
              "Catching an 8° lean")  # fmt: skip


class HeldFirst(CppController):
    """Somebody holds the robot at its 5 degree start for one second before it is armed."""

    def reset(self):
        super().reset()
        world, rng = REAL["world"], np.random.default_rng(0)
        model = world.load()
        data = mujoco.MjData(model)
        world.write(model, data, np.array(leaning(5)))
        mujoco.mj_forward(model, data)
        still = world.measure(model, data)
        for _ in range(250):
            self.act(still + ROBOT.noise * rng.standard_normal(5))
            self.library.balance_disarm(self.memory)
        self.waiting = True

    def act(self, measured, goal=None):
        inputs = super().act(measured, goal)
        if getattr(self, "waiting", False):
            self.library.balance_arm(self.memory)
            self.waiting = False
        return inputs


def lesson_4():
    kinds = (
        ("No filter", Differences), ("Complementary filter", Complementary), ("Kalman filter", KalmanFilter),
    )  # fmt: skip
    rows = []
    tested = [(name, Controller(ROBOT, Lqr(ROBOT), kind(ROBOT))) for name, kind in kinds]
    for name, controller in [
        *tested,
        ("C++: PID, complementary filter", CppController(ROBOT)),
        ("C++, held still for 1 s first", HeldFirst(ROBOT)),
    ]:
        runs = np.array([stand(controller, seed=s, **REAL) for s in range(20)])
        up, held, right = runs[:, 0] < TILT, runs[:, 1] <= HOLD, runs[:, 2] <= PITCH_ERROR
        fell = not up.any()
        rows.append([
            name, f"{up.sum()} of 20", f"{(up & held).sum()} of 20", "falls" if fell else f"±{runs[up, 1].max():.3f} m",
            f"{(up & right).sum()} of 20", "falls" if fell else f"{runs[up, 2].max():.2f}°",
        ])  # fmt: skip

    sweep = []
    for bias in (0, 1, 2, 3, 5):
        row = [f"{bias}°"]
        for _, kind in kinds[1:]:
            world = TwoWheelRobot(Params(accel_bias=bias, gyro_bias=0.5))
            lean, rolled, error = stand(
                Controller(ROBOT, Lqr(ROBOT), kind(ROBOT)), 20, noise=1, world=world
            )
            row += [f"{error:.2f}°", f"±{rolled:.3f} m" if lean < TILT else "falls"]
        sweep.append(row)

    # What the accelerometer and both filters say while it is pushed.
    controller = with_filter(Lqr(ROBOT))
    other, seen = Complementary(ROBOT), []
    act = controller.act

    def watched(measured, goal=None):
        inputs = act(measured, goal)
        seen.append([measured[2], other.update(measured, None)[1], controller.state[1]])
        return inputs

    controller.act = watched
    times, states, _ = simulate(ROBOT, controller, leaning(5), 4, disturb=push(0.2, 2.0), **REAL)
    seen, t = np.degrees(seen), times[::4]
    truth = np.degrees(states[::4, 1])
    fig, axes = plt.subplots(2, 1, figsize=(8, 5.6), sharex=True)
    axes[0].plot(t, seen[:, 0], color=OTHER, lw=0.8, label="Accelerometer")
    axes[0].plot(t, truth, color=ORANGE, lw=1.8, label="True lean")
    figures.style(axes[0], "Lean (degrees)")
    axes[1].plot(t, seen[:, 1] - truth, color=PURPLE, lw=1.4, label="Complementary filter")
    axes[1].plot(t, seen[:, 2] - truth, color=GREEN, lw=1.4, label="Kalman filter")
    axes[1].axhline(0, color=MUTED, lw=0.8)
    figures.style(axes[1], "Error of the estimate (degrees)")
    for ax in axes:
        figures.legend(ax)
    fig.suptitle("Catching a 5° lean, then a push at 2 s", x=0.012, ha="left", fontsize=12, color=INK)
    figures.save(fig, RESULTS / "lesson4_estimates.png")
    typical = [np.sqrt(np.mean((seen[:, i] - truth) ** 2)) for i in range(3)]
    figures.write_results(
        RESULTS / "lesson4_targets.md", "Filters compared",
        "The same LQR in the first three rows. Real sensors, 20 sets of random noise, 30 s from a 5° lean.",
        figures.table(["Estimate from", "Upright for 30 s", "Holds ±0.10 m", "Furthest",
                       "Static pitch error at most 2°", "Worst"], rows),
        "Typical error while being pushed (the plot): "
        f"accelerometer {typical[0]:.1f}°, complementary {typical[1]:.2f}°, Kalman {typical[2]:.2f}°.",
        "Other accelerometer biases, 20 s, one set of noise.",
        figures.table(["Accelerometer bias", "Complementary: pitch error", "Furthest",
                       "Kalman: pitch error", "Furthest"], sweep),
    )  # fmt: skip


def lesson_5():
    law = planned_move(ROBOT)
    planned = simulate(ROBOT, with_filter(law), leaning(0), 9, **REAL)
    pid = roll(with_filter(Pid(ROBOT)), 1.0, 16, **REAL)
    lqr = roll(with_filter(Lqr(ROBOT)), 1.0, 9, **REAL)
    blind_law = planned_move(ROBOT)
    blind_law.feedback = False
    blind = simulate(ROBOT, with_filter(blind_law), leaning(0), 5, **REAL)

    fell = np.flatnonzero(np.abs(blind[1][:, 1]) > np.radians(80))
    cut = fell[0] if len(fell) else None
    fig, axes = plt.subplots(3, 1, figsize=(8, 6.6), sharex=True)
    plan = law.states[:, 0], np.degrees(law.states[:, 1]), law.inputs[:, 0]
    for i, (ax, colour) in enumerate(zip(axes, COLOURS)):
        for run, end, style in ((planned, None, {"color": colour, "lw": 2, "label": "With feedback"}),
                                (blind, cut, {"color": OTHER, "lw": 1.6, "label": "Plan alone"})):  # fmt: skip
            rows = run[1][:, 0], np.degrees(run[1][:, 1]), run[2][:, 0]
            ax.plot(run[0][:end], rows[i][:end], **style)
        ax.plot(law.times, plan[i], color=INK, lw=1, ls="--", label="Plan")
    for ax, name in zip(axes, ("Distance rolled (metres)", "Lean (degrees)", "Forward volts")):
        figures.style(ax, name)
    axes[0].set_ylim(-0.6, 1.2)
    axes[1].set_ylim(-20, 20)
    figures.legend(axes[0], loc="lower right")
    fig.suptitle("Moving 1 m and stopping, with real sensors", x=0.012, ha="left", fontsize=12, color=INK)
    figures.save(fig, RESULTS / "lesson5_move.png")
    figures.record(ROBOT, planned[1][:6500], RESULTS / "lesson5_move.gif", every=2)

    rows = []
    for name, (times, states, inputs) in (("Plan with feedback", planned), ("PID, asked for 1 m", pid),
                                          ("LQR, asked for 1 m", lqr), ("Plan without feedback", blind)):
        ok = stood(states)
        rows.append([
            name, seconds(arrival(times, states, 1)), f"{states[:, 0].max() - 1:+.3f} m" if ok else "falls",
            f"{np.degrees(np.abs(states[:, 1]).max()):.1f}°" if ok else "falls",
            f"{np.abs(states[:, 3]).max():.2f} m/s" if ok else "falls",
            f"{np.abs(inputs[:, 0]).max():.1f} V",
        ])  # fmt: skip
    changed = []
    for name, extra in (("Same robot", {}), ("Body 30% heavier", {"body_mass": 1.17}), ("Battery at 6.6 V", {"battery": 6.6}),
                        ("Battery at 5 V", {"battery": 5.0}), ("Gearbox friction 0.02 N·m", {"dry_friction": 0.02})):
        world = TwoWheelRobot(replace(REAL["world"].params, **extra))
        times, states, _ = simulate(ROBOT, with_filter(law), leaning(0), 12, noise=1, world=world)
        changed.append([name, seconds(arrival(times, states, 1)), f"{states[-1, 0] - 1:+.3f} m" if stood(states) else "falls"])
    figures.write_results(
        RESULTS / "lesson5_targets.md", "Moving 1 m and stopping",
        "Real sensors with a Kalman filter. The plan has no frozen target; these are measurements.",
        f"The plan: {law.times[-1] + 0.004:.0f} s, top speed {law.states[:, 3].max():.2f} m/s, "
        f"largest lean {np.degrees(np.abs(law.states[:, 1]).max()):.1f}°, "
        f"most volts {np.abs(law.inputs[:, 0]).max():.1f}.",
        figures.table(["Method", "Within 5 cm for good", "Past the goal", "Largest lean", "Top speed", "Most volts"], rows),
        "The same plan on a robot that is not as expected.",
        figures.table(["Changed", "Within 5 cm for good", "Off at 12 s"], changed),
    )


class Timed(Mpc):
    """Writes down how long each plan took to find."""

    def reset(self):
        self.seconds = []

    def plan(self, state, goal):
        began = time.perf_counter()
        answer = super().plan(state, goal)
        self.seconds.append(time.perf_counter() - began)
        return answer


def lesson_6():
    lqr, mpc = bare(Lqr(ROBOT)), bare(Mpc(ROBOT))
    results = [stand(c, **IDEAL) for c in (lqr, mpc)]
    rows = [
        ["Upright for 30 s", "lean under 30°", *(f"{r[0]:.1f}° at most" for r in results), verdict(results[1][0] < TILT)],
        ["Hold position for 30 s", "within ±0.10 m", *(f"±{r[1]:.3f} m" for r in results), verdict(results[1][1] <= HOLD)],
    ]
    extra = [
        ["Largest lean caught", *(f"{largest_lean(c, **IDEAL)}°" for c in (lqr, mpc))],
        ["Largest push survived", *(f"{largest_push(c, **IDEAL):.2f} N·s" for c in (lqr, mpc))],
    ]
    jumps = []
    for distance in (0.2, 0.4, 0.5, 1.0, 2.0):
        row = [f"{distance} m"]
        for c in (lqr, mpc):
            times, states, _ = roll(c, distance, 14, **IDEAL)
            row += [seconds(arrival(times, states, distance)), f"{np.abs(states[:, 3]).max():.2f} m/s"] if stood(states) else ["falls", "falls"]
        jumps.append(row)
    runs = [roll(c, 0.5, 5, **IDEAL) for c in (lqr, mpc)]
    fall = np.flatnonzero(np.abs(runs[0][1][:, 1]) > np.radians(60))[0]
    fig, axes = plt.subplots(3, 1, figsize=(8, 6.8), sharex=True)
    for (times, states, inputs), end, name, colours in ((runs[0], fall, "LQR", GREY), (runs[1], None, "MPC", COLOURS)):
        for ax, values, colour in zip(axes, (states[:, 3], np.degrees(states[:, 1]), inputs[:, 0]), colours):
            ax.plot(times[:end], values[:end], color=colour, lw=1.9, label=name)
    axes[0].axhline(ROBOT.state_limits[3], color=MUTED, lw=1, ls="--")
    axes[0].axhline(ROBOT.params.battery * ROBOT.params.torque_per_volt / ROBOT.params.torque_per_speed * RADIUS,
                    color=ORANGE, lw=1, ls=":", label="As fast as the motors can turn")  # fmt: skip
    for ax, name in zip(axes, ("Speed (metres per second); dashed: MPC's limit", "Lean (degrees)", "Forward volts")):
        figures.style(ax, name)
        figures.legend(ax, loc="center right")
    fig.suptitle("Asked to jump 0.5 m: LQR outruns its motors", x=0.012, ha="left", fontsize=12, color=INK)
    figures.save(fig, RESULTS / "lesson6_speed_limit.png")
    figures.record(ROBOT, roll(mpc, 1.0, 6, **IDEAL)[1], RESULTS / "lesson6_mpc.gif", every=2)

    limits = []
    for limit in (0.1, 0.2, 0.25, 0.3, 0.4):
        c = bare(Mpc(ROBOT, state_limits={1: np.radians(20), 3: limit}))
        times, states, _ = roll(c, 1.0, 16, **IDEAL)
        limits.append([f"{limit} m/s", seconds(arrival(times, states, 1)),
                       f"{np.abs(states[:, 3]).max():.2f} m/s" if stood(states) else "falls"])  # fmt: skip
        times, states, _ = roll(with_filter(c.law), 1.0, 16, **REAL)
        limits[-1].append(seconds(arrival(times, states, 1)) if stood(states) else "falls")
    horizons = []
    for horizon in (0.04, 0.1, 0.2, 0.5, 1.0):
        c = bare(Timed(ROBOT, horizon=horizon))
        times, states, _ = roll(c, 1.0, 14, **IDEAL)
        spent = np.array(c.law.seconds) * 1000
        horizons.append([f"{horizon} s", seconds(arrival(times, states, 1)) if stood(states) else "falls",
                         f"{largest_lean(c, **IDEAL)}°", f"{np.median(spent):.2f} ms", f"{spent.max():.1f} ms"])  # fmt: skip
    figures.write_results(
        RESULTS / "lesson6_targets.md", "MPC compared with LQR",
        "Perfect sensors. Start: 5° lean.",
        figures.table(["Target", "Required", "LQR", "MPC", "MPC result"], rows),
        figures.table(["Other measurements", "LQR", "MPC"], extra),
        "Asked to jump to a new position. Time until it is within 5 cm for good.",
        figures.table(["Distance", "LQR", "LQR top speed", "MPC", "MPC top speed"], jumps),
        "MPC asked to go 1 m, with other speed limits.",
        figures.table(["Speed limit", "Within 5 cm", "Fastest it went", "Within 5 cm, real sensors"], limits),
        "How far ahead it plans, asked to go 1 m. Times are from one PC and change from run to run.",
        figures.table(["Look-ahead", "Within 5 cm", "Largest lean caught", "Typical plan", "Slowest plan"], horizons),
    )


def learned():
    """The policy trained on the dashboard, or None."""
    path = RESULTS / "policy_balance.npz"
    return Learned(ROBOT, Policy.load(ROBOT, path)) if path.exists() else None


def lesson_7():
    law = learned()
    lqr = stand(with_filter(Lqr(ROBOT)), **REAL)
    mine = stand(with_filter(law), **REAL) if law else None
    rows = []
    for i, (name, required, form, most) in enumerate((
        ("Upright for 30 s", "lean under 30°", "{:.1f}° at most", TILT), ("Hold position for 30 s", "within ±0.10 m", "±{:.3f} m", HOLD),
    )):  # fmt: skip
        rows.append([name, required, form.format(lqr[i]), form.format(mine[i]) if mine else "Not trained yet",
                     verdict(mine[i] <= most) if mine else "-"])  # fmt: skip
    figures.write_results(
        RESULTS / "lesson7_targets.md", "The learned policy", "Real sensors with a Kalman filter.",
        figures.table(["Target", "Required", "LQR", "Learned", "Learned result"], rows),
    )


def lesson_8():
    laws = [("PID", Pid(ROBOT)), ("LQR", Lqr(ROBOT)), ("MPC", Mpc(ROBOT))]
    methods = [(name, with_filter(law)) for name, law in laws]
    methods.insert(1, ("PID in C++, own filter", CppController(ROBOT)))
    if learned():
        methods.append(("Learned", with_filter(learned())))
    rows = []
    for name, c in methods:
        lean, rolled, error = stand(c, **REAL)
        times, states, _ = roll(c, 1.0, 16, **REAL)
        rows.append([
            name, verdict(lean < TILT), f"±{rolled:.3f} m, {verdict(rolled <= HOLD)}",
            f"{error:.2f}°, {verdict(error <= PITCH_ERROR)}", f"{largest_lean(c, **REAL)}°",
            f"{largest_push(c, **REAL):.2f} N·s", seconds(arrival(times, states, 1)) if stood(states) else "falls",
        ])  # fmt: skip
    times, states, _ = simulate(ROBOT, with_filter(planned_move(ROBOT)), leaning(0), 9, **REAL)
    rows.append(["Planned move", "-", "-", "-", "-", "-", seconds(arrival(times, states, 1))])
    if not learned():
        rows.append(["Learned", *["Not trained yet"] * 6])

    motors = []
    for name, params in (
        ("Full, 8.4 V", Params(battery=8.4)), ("Nominal, 7.4 V", Params()), ("Low, 6.6 V", Params(battery=6.6)),
        ("Very low, 6.0 V", Params(battery=6.0)),
        ("7.4 V, 34:1 gearbox", Params(gear=34.0)), ("6.6 V, 34:1 gearbox", Params(gear=34.0, battery=6.6)),
        ("7.4 V, 20:1 gearbox", Params(gear=20.4)),
    ):  # fmt: skip
        plant = TwoWheelRobot(params)
        world = TwoWheelRobot(replace(params, motion_error=0))
        c = Controller(plant, Lqr(plant))
        m = Controller(plant, Mpc(plant))
        motors.append([
            name, f"{params.battery * params.torque_per_volt:.2f} N·m",
            f"{params.battery * params.torque_per_volt / params.torque_per_speed * RADIUS:.2f} m/s",
            f"{largest_lean(c, plant, world=world)}°", f"{largest_push(c, plant, world=world):.2f} N·s",
            f"{largest_push(m, plant, world=world):.2f} N·s",
        ])  # fmt: skip

    guesses = []
    for name, extra in (
        ("As modelled", {}), ("No rotor inertia", {"rotor_inertia": 0.0}), ("Half the rotor inertia", {"rotor_inertia": 2.5e-7}),
        ("Twice the rotor inertia", {"rotor_inertia": 1e-6}), ("Body 30% heavier", {"body_mass": 1.17}),
        ("Centre of mass at 0.05 m", {"com_height": 0.05}), ("Centre of mass at 0.11 m", {"com_height": 0.11}),
        ("Gearbox friction 0.02 N·m", {"dry_friction": 0.02}), ("Slippery floor, grip 0.2", {"grip": 0.2}),
    ):  # fmt: skip
        world = TwoWheelRobot(replace(REAL["world"].params, **extra))
        real = {"noise": 1.0, "world": world}
        row = [name]
        for c in (with_filter(Lqr(ROBOT)), CppController(ROBOT)):
            lean, rolled, _ = stand(c, **real)
            row += [f"±{rolled:.3f} m" if lean < TILT else "falls", f"{largest_push(c, **real):.2f} N·s"]
        guesses.append(row)
    figures.write_results(
        RESULTS / "lesson8_summary.md", "Every method on the same tests",
        "Real sensors: noise, a 1° accelerometer bias and a 0.5°/s gyro bias. The shared Kalman "
        "filter, except for the C++ controller, which has its own complementary filter.",
        figures.table(["Method", "Upright 30 s", "Holds ±0.10 m for 30 s", "Static pitch error (2°)",
                       "Largest lean caught", "Largest push survived", "1 m move, within 5 cm"], rows),
        "Are the motors fast enough? Perfect sensors, and controllers that know the motor and battery. "
        "The push lasts 0.1 s, on the centre of mass.",
        figures.table(["Battery and motor", "Stall torque each", "Top speed", "LQR: largest lean", "LQR: largest push",
                       "MPC: largest push"], motors),
        "The robot is not what the controller believes. Real sensors.",
        figures.table(["Changed", "LQR with Kalman: furthest in 30 s", "Largest push", "C++: furthest in 30 s", "Largest push"], guesses),
    )  # fmt: skip


LESSONS = {n: globals()[f"lesson_{n}"] for n in range(1, 9)}


def run(number):
    LESSONS[number]()


if __name__ == "__main__":
    RESULTS.mkdir(exist_ok=True)
    chosen = [int(n) for n in sys.argv[1:]] or sorted(LESSONS, key=lambda n: -(n in (4, 8)))
    if len(chosen) == 1:
        run(chosen[0])
    else:
        with Pool(2) as pool:
            pool.map(run, chosen, chunksize=1)
