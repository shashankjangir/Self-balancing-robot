"""Lessons 1 to 8 for the ball and plate. Give lesson numbers, or none for all of them.

Writes plots, tables and videos to results/ as lessonN_*.
"""

import copy
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import matplotlib.pyplot as plt
import mujoco
import numpy as np

import ball_and_plate as bp
import plan_ball_and_plate
from control import Controller, Differences, KalmanFilter, Lqr, Mpc
from figures import BLUE, GREEN, INK, MUTED, ORANGE, OTHER, PURPLE, legend, record, save, style, table, verdict, write_results
from learning import Learned, Policy
from plant import simulate

RESULTS = Path(__file__).with_name("results")
PLANT = bp.BallAndPlate()
SEEDS = 20

# How the two targets are measured. Fixed before any controller was tested.
START = 0.1 * np.array([np.cos(np.pi / 6), np.sin(np.pi / 6)])  # 100 mm from the middle
CLOSE, SOON = 0.01, 3.0  # m and s
TURNS = 3  # of the circle, the first of which does not count
TRACK_LIMIT = 0.015  # m


def distance(states, goals=0):
    """How far the ball is from where it should be, in metres."""
    return np.linalg.norm(states[:, :2] - goals, axis=1)


def reach(controller, start=START, duration=6.0, **options):
    """Bring the ball to the middle. Returns the seconds until it is there for good."""
    times, states, inputs = simulate(PLANT, controller, [*start, 0, 0, 0, 0], duration, **options)
    return arrival(times, distance(states)), times, states, inputs


def arrival(times, far, limit=CLOSE):
    outside = np.flatnonzero(far > limit)
    if not len(outside):
        return 0.0
    return np.inf if outside[-1] == len(times) - 1 else float(times[outside[-1] + 1])


def track(controller, goal=None, **options):
    """Follow the circle. Returns the RMS distance from the goal after the first turn."""
    goal = goal or bp.circle()
    times, states, _ = simulate(
        PLANT, controller, np.zeros(6), TURNS * bp.CIRCLE_PERIOD, goal=goal, **options
    )
    wanted = np.array([goal(t)[:2] for t in times])
    counts = times >= bp.CIRCLE_PERIOD
    return float(np.sqrt(np.mean(distance(states, wanted)[counts] ** 2))), times, states, wanted


# Small helpers


def controller(name, filtered=False):
    """A fresh controller by name."""
    laws = {"PID": bp.Pid, "LQR": Lqr, "MPC": Mpc, "Planned": bp.PlannedMove}
    return Controller(PLANT, laws[name](PLANT), (KalmanFilter if filtered else Differences)(PLANT))


def learned():
    """The trained policy, or None."""
    path = RESULTS / "policy_hold.npz"
    if path.exists():
        return Controller(PLANT, Learned(PLANT, Policy.load(PLANT, path)), KalmanFilter(PLANT))


def fixed(x, y):
    return lambda _time: np.array([x, y, 0, 0, 0, 0.0])


def seconds(value):
    return f"{value:.2f} s" if np.isfinite(value) else "never"


def mm(metres, digits=1):
    return f"{1000 * metres:.{digits}f} mm"


def furthest(states):
    """The largest distance from the middle in x or in y, to compare with the edge."""
    far = np.abs(states[:, :2]).max()
    return "falls off" if far > bp.EDGE else mm(far, 0)


def target_rows(names, filtered=False, noise=0):
    rows = [["100 mm away to within ±10 mm", f"within {SOON:.0f} s"],
            ["Follow the circle, RMS error", f"under {mm(TRACK_LIMIT, 0)}"]]  # fmt: skip
    for name in names:
        arrived = reach(controller(name, filtered), noise=noise)[0]
        error = track(controller(name, filtered), noise=noise)[0]
        rows[0] += [seconds(arrived), verdict(arrived <= SOON)]
        rows[1] += [mm(error), verdict(error < TRACK_LIMIT)]
    return rows


def target_table(names, **options):
    header = ["Target", "Required"]
    for name in names:
        header += [name, "Result"]
    return table(header, target_rows(names, **options))


class Replay(bp.BallAndPlate):
    """Shows saved MuJoCo positions, so that a falling ball is seen to fall."""

    def write(self, model, data, state):
        data.qpos[:] = state


def video(path, name, start, duration, every=1, **options):
    """Records a run exactly as it happened."""
    spots = []
    simulate(PLANT, name, start, duration,
             disturb=lambda _time, _model, data: spots.append(data.qpos.copy()), **options)  # fmt: skip
    record(Replay(), spots, RESULTS / path, every=every)


class Script(Controller):
    """Not a controller: tilts the plate as a function of time says."""

    def __init__(self, tilts):
        self.tilts = tilts

    def reset(self):
        self.step = 0

    def act(self, _measured, _goal=None):
        self.step += 1
        return self.tilts((self.step - 1) * PLANT.period)


def by_equations(start, inputs):
    states = [np.asarray(start, dtype=float)]
    for push in inputs[:-1]:
        states.append(PLANT.step(states[-1], push, 0.001))
    return np.array(states)


def with_offset(states):
    """Speed in x from the longer equation of lesson 1, given the tilts that MuJoCo made."""
    x, tilt = states[:, 0], states[:, 2]
    rate = np.gradient(tilt, 0.001)
    height = bp.TOP + 1.4 * PLANT.params.ball_radius
    pull = 5 / 7 * (PLANT.params.gravity * np.sin(tilt) + x * rate**2)
    return np.concatenate([[0], np.cumsum(pull)[:-1]]) * 0.001 - 5 / 7 * height * (rate - rate[0])


# The lessons


def lesson1():
    waves = lambda t: np.radians([6 * np.sin(5 * t), 6 * np.sin(4 * t + 1)])  # noqa: E731
    start = [0, 0, 0, 0, -0.14, -0.1]  # so that the ball swings about the middle
    times, states, inputs = simulate(PLANT, Script(waves), start, 3)
    ours = by_equations(start, inputs)
    gaps = np.abs(states - ours).max(axis=0)

    step = Script(lambda t: np.radians([5.0, 0]))
    t2, jump, u2 = simulate(PLANT, step, np.zeros(6), 0.5)
    simple, longer = by_equations(np.zeros(6), u2), with_offset(jump)

    fig, axes = plt.subplots(1, 2, figsize=(10, 3.4))
    for i, colour, name in ((0, BLUE, "x"), (1, ORANGE, "y")):
        axes[0].plot(times, 1000 * states[:, i], color=colour, lw=3, alpha=0.4, label=f"{name}, MuJoCo")
        axes[0].plot(times, 1000 * ours[:, i], color=colour, lw=1.2, ls="--", label=f"{name}, equations")
    style(axes[0], "Gentle waves: ball position (mm)")
    legend(axes[0], ncol=2)
    axes[1].plot(t2, 1000 * jump[:, 4], color=BLUE, lw=3, alpha=0.4, label="MuJoCo")
    axes[1].plot(t2, 1000 * simple[:, 4], color=INK, lw=1.2, ls="--", label="Simple equations")
    axes[1].plot(t2, 1000 * longer, color=GREEN, lw=1.2, label="With the offset")
    style(axes[1], "Sudden 5° command: ball speed (mm/s)")
    legend(axes[1])
    save(fig, RESULTS / "lesson1_check.png")

    rows = []
    for name, change in (("Steel, 0.26 kg, 20 mm radius", {}), ("Same size, 0.03 kg", {"ball_mass": 0.03}),
                         ("Small, 10 mm radius", {"ball_radius": 0.01}), ("No friction", {"friction": 0})):  # fmt: skip
        world = bp.BallAndPlate(bp.Params(**change))
        tilt = np.radians(5)
        _, run, _ = simulate(world, Script(lambda t: [tilt, 0]), [-0.1, 0, tilt, 0, 0, 0], 0.6)
        rows.append([name, f"{(run[600, 4] - run[100, 4]) / 0.5:.3f} m/s²"])
    g = PLANT.params.gravity * np.sin(np.radians(5))
    write_results(
        RESULTS / "lesson1_check.md", "The model checked against MuJoCo",
        "Gentle waves: 6° tilts on both axes for 3 s.",
        table(["Number", "Largest gap"], [
            ["Ball position", mm(gaps[:2].max())], ["Tilt", f"{np.degrees(gaps[2:4].max()):.2f}°"],
            ["Ball speed", f"{1000 * gaps[4:].max():.1f} mm/s"]]),
        "Sudden 5° command: largest speed gap in 0.5 s.",
        table(["Equations", "Largest gap"], [
            ["Simple", f"{1000 * np.abs(simple[:, 4] - jump[:, 4]).max():.1f} mm/s"],
            ["With the offset", f"{1000 * np.abs(longer - jump[:, 4]).max():.1f} mm/s"],
            ["Ball goes backwards by", mm(-jump[:, 0].min(), 2)]]),
        f"Acceleration on a plate held at 5°. By hand: {5 / 7 * g:.3f} m/s² rolling, {g:.3f} sliding.",
        table(["Ball", "Acceleration in MuJoCo"], rows),
    )  # fmt: skip
    video("lesson1_roll_off.gif", Script(lambda t: np.zeros(2)), [-0.1, -0.02, 0, 0, 0.2, 0.03], 2.2)


def tip_bench(_time, model, _data):
    """A bench that is not level: 1° down towards +x."""
    model.opt.gravity[:] = 9.81 * np.sin(np.radians(1)), 0, -9.81 * np.cos(np.radians(1))


def lesson2():
    g = bp.Gains()
    parts = (("P only", bp.Gains(g.p, 0, 0), OTHER), ("P and D", bp.Gains(g.p, 0, g.d), ORANGE), ("PID", g, BLUE))
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.4))
    rows = []
    for name, gains, colour in parts:
        arrived, times, states, _ = reach(Controller(PLANT, bp.Pid(PLANT, gains)), duration=6)
        off = np.abs(states[:, :2]).max(axis=1) > bp.EDGE
        shown = slice(0, np.argmax(off) if off.any() else 3000)
        axes[0].plot(times[shown], 1000 * states[shown, 0], color=colour, lw=1.8, label=name)
        cells = [name, "falls off" if off.any() else seconds(arrived)]
        if gains.d:
            times, states, _ = simulate(PLANT, Controller(PLANT, bp.Pid(PLANT, gains)), np.zeros(6), 15, disturb=tip_bench)
            axes[1].plot(times, 1000 * states[:, 0], color=colour, lw=1.8, label=name)
            cells.append(mm(states[-1, 0]))
        rows.append([*cells, "-"][:3])
    style(axes[0], "From 100 mm away: ball x (mm)")
    style(axes[1], "On a bench that is 1° off level: ball x (mm)")
    legend(axes[0])
    legend(axes[1])
    save(fig, RESULTS / "lesson2_build_up.png")
    write_results(
        RESULTS / "lesson2_targets.md", "PID on each axis", target_table(["PID"]),
        table(["Controller", "Arrives from 100 mm", "Error after 15 s on a 1° bench"], rows),
    )  # fmt: skip


def lesson3():
    def no_speed(time):
        return bp.circle()(time) * [1, 1, 1, 1, 0, 0]

    fig, axes = plt.subplots(1, 2, figsize=(9, 4.3))
    extra = []
    for ax, goal, title in ((axes[0], None, "Goal has a speed"), (axes[1], no_speed, "Goal is only a place")):
        cells = [title]
        for name, colour in (("PID", OTHER), ("LQR", BLUE)):
            error, times, states, wanted = track(controller(name), goal)
            late = times >= bp.CIRCLE_PERIOD
            ax.plot(*(1000 * states[late, :2].T), color=colour, lw=1.8, label=f"{name}, {mm(error)}")
            cells.append(mm(error))
        ax.plot(*(1000 * wanted[late].T), color=INK, lw=1, ls=":", label="Goal")
        ax.set_aspect("equal")
        style(ax, title)
        legend(ax, loc="center")
        extra.append(cells)
    save(fig, RESULTS / "lesson3_circle.png", "Ball x (mm)")

    # How hard LQR may push before the offset of lesson 1 spoils it.
    height = bp.TOP + 1.4 * PLANT.params.ball_radius
    rows = []
    for tilt in (1, 2, 3, 5, 10):
        law = Lqr(PLANT, input_tolerances=np.radians([tilt] * 2))
        cells = [f"{tilt}°", f"{law.gains[0, 0]:.2f}", f"{law.gains[0, 4]:.2f}"]
        for lag in (0.05, 0.02):
            world = bp.BallAndPlate(bp.Params(servo_lag=lag))
            arrived, *_, inputs = reach(Controller(PLANT, law), world=world)
            shakes = np.abs(np.diff(inputs[-1000:], axis=0)).max() > np.radians(1)
            cells.append("shakes" if shakes else seconds(arrived))
        rows.append(cells)
    limits = [f"{lag / (5 / 7 * height):.2f}" for lag in (0.05, 0.02)]
    gains = Lqr(PLANT).gains[0, [0, 2, 4]]
    write_results(
        RESULTS / "lesson3_targets.md", "LQR compared with PID", target_table(["PID", "LQR"]),
        table(["LQR's gain on", "Value"], [["Position", f"{gains[0]:.2f} rad/m"], ["Tilt", f"{gains[1]:.2f}"],
                                           ["Speed", f"{gains[2]:.2f} rad·s/m"]]),
        table(["Circle, RMS error", "PID", "LQR"], extra),
        "Arrival from 100 mm, for more and more accepted tilt.",
        table(["Accepted tilt", "Position gain", "Speed gain", "Servo lag 0.05 s", "Servo lag 0.02 s"], rows),
        f"Speed gain where the simple sum says it must start to shake: {limits[0]} and {limits[1]}.",
    )  # fmt: skip


class SlowCamera:
    """An estimator behind a camera that gives a new picture only every fifth step: 50 Hz."""

    def __init__(self, kind, knows):
        self.knows = knows  # whether the filter is told which pictures are old
        self.plant = copy.copy(PLANT)
        self.inner = kind(self.plant)
        self.reset()

    def reset(self):
        self.count = 0
        self.inner.reset()

    def update(self, measured, inputs):
        new = self.count % 5 == 0
        self.count += 1
        if new:
            self.picture = measured[:2]
        # An old picture says nothing new, which is the same as a very noisy one.
        old = np.array([1e3, 1e3, 1, 1])
        self.plant.noise = PLANT.noise * (old if self.knows and not new else 1)
        return self.inner.update(np.concatenate([self.picture, measured[2:]]), inputs)


def many(make, seeds=SEEDS):
    """Both targets with the usual noise, for many random seeds."""
    arrived = [reach(make(), noise=1, seed=s)[0] for s in range(seeds)]
    errors = [track(make(), noise=1, seed=s)[0] for s in range(seeds)]
    return [
        f"{sum(a <= SOON for a in arrived)} of {seeds}", seconds(max(arrived)),
        f"{sum(e < TRACK_LIMIT for e in errors)} of {seeds}", mm(max(errors)),
    ]  # fmt: skip


HEADER = ["Arrives within 3 s", "Slowest", "Circle under 15 mm", "Worst RMS"]


def lesson4():
    rows = [[name, "Kalman" if f else "none", *many(lambda: controller(name, f))]
            for name in ("PID", "LQR") for f in (False, True)]  # fmt: skip
    law = Lqr(PLANT)
    fig, axes = plt.subplots(3, 1, figsize=(8, 6.4), sharex=True)
    speeds = []
    for name, kind, colour in (("No filter", Differences, OTHER), ("Kalman filter", KalmanFilter, BLUE)):
        seen = []

        class Watched(kind):
            def update(self, measured, inputs):
                seen.append(super().update(measured, inputs).copy())
                return seen[-1]

        _, times, states, inputs = reach(Controller(PLANT, law, Watched(PLANT)), noise=1, duration=3)
        seen = np.array(seen)
        axes[0].plot(times, 1000 * states[:, 0], color=colour, lw=1.8, label=name)
        axes[1].plot(times[::4], 1000 * seen[:, 4], color=colour, lw=1.2, label=name)
        axes[2].plot(times, np.degrees(inputs[:, 0]), color=colour, lw=1.2, label=name)
        speeds.append([name, f"{1000 * np.sqrt(np.mean((seen[50:, 4] - states[::4][50:, 4]) ** 2)):.0f} mm/s"])
    axes[1].plot(times, 1000 * states[:, 4], color=INK, lw=1, ls="--", label="True speed, with filter")
    axes[1].set_ylim(-700, 700)
    for ax, title in zip(axes, ("Ball x (mm)", "Estimated speed in x (mm/s)", "Commanded tilt x (degrees)")):
        style(ax, title)
        legend(ax, loc="upper right")
    save(fig, RESULTS / "lesson4_noise.png")
    write_results(
        RESULTS / "lesson4_targets.md", "Noisy sensors, with and without the filter",
        "Camera noise 1 mm, tilt noise 0.2°, 20 random seeds.",
        table(["Controller", "Filter", *HEADER], rows),
        table(["Speed worked out by", "Typical error, LQR from 100 mm"], speeds),
    )  # fmt: skip


def shove(now, _model, data):
    """A flick after 1 s: the ball suddenly rolls at 0.2 m/s."""
    if abs(now - 1) < 0.0004:
        data.qvel[6] += 0.2
        data.qvel[9:12] += _to_ball(data, [0, 0.2 / PLANT.params.ball_radius, 0])


def _to_ball(data, spin):
    """A turning speed in the room's directions, in the ball's own."""
    back, found = np.zeros(4), np.zeros(3)
    mujoco.mju_negQuat(back, data.qpos[9:13])
    mujoco.mju_rotVecQuat(found, np.array(spin, dtype=float), back)
    return found


def lesson4_camera():
    law = Lqr(PLANT)
    rows = []
    for name, estimator in (
        ("250 Hz, Kalman filter", lambda: KalmanFilter(PLANT)),
        ("50 Hz, no filter", lambda: SlowCamera(Differences, False)),
        ("50 Hz, filter thinks every picture is new", lambda: SlowCamera(KalmanFilter, False)),
        ("50 Hz, filter skips old pictures", lambda: SlowCamera(KalmanFilter, True)),
    ):
        rows.append([name, *many(lambda: Controller(PLANT, law, estimator()), 5)])

    trusting = []
    for change in (0.0, 0.02, 0.2):
        plant = copy.copy(PLANT)
        plant.unknown_change = np.array([0, 0, 0, 0, change, change])
        runs = [simulate(PLANT, Controller(PLANT, law, KalmanFilter(plant)), np.zeros(6), 12, noise=1, disturb=d)[1]
                for d in (tip_bench, shove)]  # fmt: skip
        trusting.append([f"{change} m/s", mm(runs[0][-3000:, 0].mean()), mm(runs[1][:, 0].max())])
    write_results(RESULTS / "lesson4_camera.md", "More about the filter", "LQR with a slower camera, 5 random seeds.",
                  table(["Camera", *HEADER], rows),
                  "LQR and the filter, with and without room for speed changes that no servo made.",
                  table(["Unknown change of speed", "Off centre, bench 1° off level", "Shoved at 0.2 m/s: ball gets to"],
                        trusting))  # fmt: skip


CORNERS = [-0.1, -0.1, 0, 0, 0, 0]
CORNER = fixed(0.1, 0.1)


def cross(control, goal=CORNER, **options):
    """Corner to corner. Returns the arrival time, how far past the corner it goes, and the run."""
    times, states, inputs = simulate(PLANT, control, CORNERS, 4, goal=goal, **options)
    past = max(0.0, states[:, :2].max() - 0.1)
    return arrival(times, distance(states, CORNER(0)[:2])), past, times, states, inputs


def planned(motion=None, feedback=True):
    law = bp.PlannedMove(PLANT, motion)
    law.feedback = feedback
    return Controller(PLANT, law, KalmanFilter(PLANT))


def lesson5():
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.6))
    rows = []
    for name, make, colour in (("LQR, one jump", lambda: controller("LQR", True), OTHER), ("Plan with feedback", planned, BLUE),
                               ("Plan, no feedback", lambda: planned(feedback=False), PURPLE)):  # fmt: skip
        runs = [cross(make(), noise=1, seed=s) for s in range(SEEDS)]
        fell = sum(np.abs(run[3][:, :2]).max() > bp.EDGE for run in runs)
        _, _, times, states, inputs = runs[0]
        moving = times <= 1.5
        axes[0].plot(times[moving], 1000 * states[moving, 0], color=colour, lw=1.8, label=name)
        axes[1].plot(times[moving], np.degrees(states[moving, 2]), color=colour, lw=1.8, label=name)
        rows.append([
            name, seconds(np.median([r[0] for r in runs])), seconds(max(r[0] for r in runs)),
            mm(max(r[1] for r in runs)), f"{np.degrees(max(np.abs(r[4]).max() for r in runs)):.1f}°",
            mm(np.median([np.linalg.norm(r[3][1100, :2] - 0.1) for r in runs])), f"{fell} of {SEEDS}",
        ])  # fmt: skip
    law = planned().law
    axes[0].plot(law.times, 1000 * law.states[:, 0], color=INK, lw=1, ls=":", label="The plan")
    axes[1].plot(law.times, np.degrees(law.states[:, 2]), color=INK, lw=1, ls=":", label="The plan")
    style(axes[0], "Ball x (mm)")
    style(axes[1], "Tilt x (degrees)")
    legend(axes[0])
    save(fig, RESULTS / "lesson5_move.png")

    speeds = []
    for duration in (1.0, 1.1, 1.3, 1.6):
        cells = [f"{duration} s"]
        for smooth in (0.2, plan_ball_and_plate.SMOOTH):
            motion = plan_ball_and_plate.plan(duration, smooth)
            runs = [cross(planned(motion), noise=1, seed=s) for s in range(5)]
            cells += [seconds(np.median([r[0] for r in runs])), mm(max(r[1] for r in runs))]
        speeds.append(cells)
    write_results(
        RESULTS / "lesson5_move.md", "From corner to corner",
        "283 mm along the diagonal, with the usual noise and the Kalman filter. 20 random seeds.",
        table(["Method", "Typical arrival within 10 mm", "Slowest", "Furthest past the corner", "Largest command", "Distance left after 1.1 s", "Fell off"], rows),
        "Plans of other lengths, 5 seeds each. Sudden means a low price on changes of tilt.",
        table(["Planned time", "Sudden: arrives", "Goes past by", "Smooth: arrives", "Goes past by"], speeds),
    )  # fmt: skip
    video("lesson5_move.gif", planned(), CORNERS, 2.2, noise=1)


class Timed(Mpc):
    def push(self, state, goal):
        began = time.perf_counter()
        inputs = super().push(state, goal)
        self.spent = [*getattr(self, "spent", []), time.perf_counter() - began]
        return inputs


def lesson6():
    outside = bp.circle(0.1, 6, (0.06, 0))  # its right side is 10 mm past the edge
    tests = (
        ("Stop at 125 mm, from the other side", [-0.12, 0, 0, 0, 0, 0], fixed(0.125, 0), 4),
        ("Stop at 140 mm, from the other side", [-0.12, 0, 0, 0, 0, 0], fixed(0.14, 0), 4),
        ("Circle that leaves the plate", np.zeros(6), outside, 14),
    )
    rows, runs = [], {}
    for title, start, goal, duration in tests:
        cells = [title]
        for name, filtered in (("LQR", True), ("MPC", True), ("MPC", False)):
            _, states, _ = simulate(PLANT, controller(name, filtered), start, duration, goal=goal, noise=int(filtered))
            cells.append(furthest(states))
            runs[title, name, filtered] = states
        rows.append(cells)
    fig, ax = plt.subplots(figsize=(5.6, 5.2))
    points = np.array([outside(t)[:2] for t in np.linspace(0, 6, 200)])
    ax.plot(*(1000 * points.T), color=INK, lw=1, ls=":", label="Goal")
    for name, colour in (("LQR", OTHER), ("MPC", BLUE)):
        states = runs[tests[2][0], name, True]
        off = np.abs(states[:, :2]).max(axis=1) > bp.EDGE
        states = states[: np.argmax(off) if off.any() else None]
        ax.plot(*(1000 * states[:, :2].T), color=colour, lw=1.8, label=name)
        if off.any():
            ax.plot(*(1000 * states[-1, :2]), "x", color=ORANGE, ms=9, mew=2, label="Falls off")
    ax.add_patch(plt.Rectangle((-150, -150), 300, 300, fill=False, color=MUTED, lw=1.5))
    ax.axvline(130, color=MUTED, lw=1, ls="--")
    ax.set_xlim(-160, 175)
    ax.set_ylim(-160, 160)
    ax.set_aspect("equal")
    style(ax, "Seen from above (mm). Dashed: MPC's limit")
    legend(ax, loc="center left")
    save(fig, RESULTS / "lesson6_edge.png", "Ball x (mm)")

    gentle = []
    for limit in (12, 6, 3):
        law = Mpc(PLANT, input_limits=np.radians([limit] * 2))
        arrived, *_, inputs = reach(Controller(PLANT, law, KalmanFilter(PLANT)), noise=1)
        gentle.append([f"{limit}°", seconds(arrived), f"{np.degrees(np.abs(inputs).max()):.1f}°"])
    law = Timed(PLANT)
    simulate(PLANT, Controller(PLANT, law, KalmanFilter(PLANT)), np.zeros(6), 14, goal=outside, noise=1)
    spent = 1000 * np.array(law.spent)
    prices = []
    for price in (100, 10, 1, 0.1):
        plant = copy.copy(PLANT)
        plant.limit_price = price
        cells = [price]
        for _, start, goal, duration in tests[1:]:
            _, states, _ = simulate(PLANT, Controller(PLANT, Mpc(plant), KalmanFilter(PLANT)), start, duration, goal=goal, noise=1)
            cells.append(furthest(states))
        prices.append(cells)
    write_results(
        RESULTS / "lesson6_targets.md", "MPC compared with LQR", target_table(["LQR", "MPC"]),
        "Furthest from the middle in x or y. The plate ends at 150 mm, and MPC was told 130 mm. "
        "The filtered runs have the usual noise. The last column has perfect sensors.",
        table(["Test", "LQR, filter", "MPC, filter", "MPC, no filter"], rows),
        "The same tests for MPC with the filter, for different prices on passing the limit.",
        table(["Price", "Stop at 140 mm", "Circle that leaves the plate"], prices),
        table(["Tilt limit given to MPC", "Arrives from 100 mm", "Largest command"], gentle),
        f"Time to plan, on one busy PC: typically {np.median(spent):.2f} ms, at most {spent.max():.1f} ms.",
    )  # fmt: skip
    video("lesson6_edge.gif", controller("MPC", True), np.zeros(6), 7, goal=outside, noise=1, every=2)


def lesson7():
    policy = learned()
    if not policy:
        write_results(RESULTS / "lesson7_learned.md", "Reinforcement learning", "Not trained yet.")
        return
    arrived = reach(policy, noise=1)[0]
    error = track(learned(), noise=1)[0]
    write_results(RESULTS / "lesson7_learned.md", "Reinforcement learning", table(
        ["Target", "Required", "Learned", "Result"],
        [["100 mm away to within ±10 mm", "within 3 s", seconds(arrived), verdict(arrived <= SOON)],
         ["Follow the circle, RMS error", "under 15 mm", mm(error), verdict(error < TRACK_LIMIT)]],
    ))  # fmt: skip


def lesson8():
    methods = {name: (lambda n=name: controller(n, True)) for name in ("PID", "LQR", "MPC")}
    if learned():
        methods["Learned"] = learned
    rows = []
    for name, make in methods.items():
        perfect = make()
        if name != "Learned":
            perfect = controller(name)
        noisy = [reach(make(), noise=1, seed=s)[0] for s in range(5)]
        errors = [track(make(), noise=1, seed=s)[0] for s in range(5)]
        _, tipped, _ = simulate(PLANT, make(), np.zeros(6), 15, noise=1, disturb=tip_bench)
        arrival_time, past, *_ = cross(make(), noise=1)
        _, edge, _ = simulate(PLANT, make(), np.zeros(6), 14, goal=bp.circle(0.1, 6, (0.06, 0)), noise=1)
        rows.append([
            name, seconds(reach(perfect)[0]), seconds(max(noisy)), mm(max(errors)),
            mm(np.abs(tipped[-1000:, 0].mean())), f"{seconds(arrival_time)}, {mm(past)}", furthest(edge),
        ])  # fmt: skip
    arrival_time, past, *_ = cross(planned(), noise=1)
    rows.append(["Planned move", *["-"] * 4, f"{seconds(arrival_time)}, {mm(past)}", "-"])
    if not learned():
        rows.append(["Learned", *["Not trained yet"] * 6])
    write_results(
        RESULTS / "lesson8_all.md", "Every method on the same tests",
        "All but the first column use the usual sensor noise and the Kalman filter.",
        table(["Method", "From 100 mm, perfect sensors", "With noise, slowest of 5", "Circle RMS, worst of 5",
               "Off centre, bench 1° off level", "Corner to corner: arrival, past it", "Circle that leaves the plate"], rows),
    )  # fmt: skip


if __name__ == "__main__":
    jobs = {"1": [lesson1], "2": [lesson2], "3": [lesson3], "4": [lesson4, lesson4_camera],
            "5": [lesson5], "6": [lesson6], "7": [lesson7], "8": [lesson8]}  # fmt: skip
    chosen = [job for number in (sys.argv[1:] or jobs) for job in jobs[number]]
    chosen.sort(key=lambda job: job.__name__ not in ("lesson4", "lesson4_camera"))  # longest first
    with Pool(min(2, len(chosen))) as pool:
        for running in [pool.apply_async(job) for job in chosen]:
            running.get()
