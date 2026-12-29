"""Makes every plot, table and video of the double pendulum lessons. Writes to results/.

    python lessons_double_pendulum.py 3    only lesson 3
    python lessons_double_pendulum.py      all of them
"""

import sys
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace

import mujoco
import numpy as np
from scipy.integrate import solve_ivp

import double_pendulum as dp
import figures as fg
from control import Controller, KalmanFilter, Lqr, Mpc
from figures import BLUE, GREEN, INK, MUTED, ORANGE, OTHER, PURPLE, plt
from learning import Learned, Policy
from plant import settled_after, simulate
from tune_double_pid import growth

PLANT = dp.DoublePendulum()
DEGREE = np.radians(1)
LEANS = {"Same way": (3, 3), "Opposite ways": (3, -3)}
SEEDS = 20


def leaning(lower, upper, cart=0.0):
    return np.array([cart, lower * DEGREE, upper * DEGREE, 0, 0, 0])


def run(law, start, seconds, filtered=False, **options):
    """Times, wrapped states and forces."""
    estimator = KalmanFilter(PLANT) if filtered else None
    times, states, forces = simulate(
        PLANT, Controller(PLANT, law, estimator), start, seconds, **options
    )
    return times, PLANT.wrap(states.T).T, forces[:, 0]


def recovery(times, states):
    """Seconds until both rods are within 1 degree for good, or infinity. Hitting the rail fails."""
    if np.abs(states[:, 0]).max() >= dp.RAIL:
        return np.inf
    return settled_after(times, states, {1: DEGREE, 2: DEGREE})


def largest_lean(states):
    return np.degrees(np.abs(states[:, 1:3]).max())


def seconds(value, limit):
    return f"{value:.2f} s" if np.isfinite(value) else f"Not in {limit} s"


def effort(forces):
    return float((forces**2).sum() * 0.001)


def target_rows(law, **options):
    """[target, required, measured, passed] for the frozen balancing targets."""
    rows = []
    for name, leans in LEANS.items():
        found = recovery(*run(law, leaning(*leans), 10, **options)[:2])
        rows.append([f"Recover from 3° on both, {name.lower()}", "within 5 s", seconds(found, 10), found <= 5])
    _, states, _ = run(law, leaning(0.5, 0.5), 30, **options)
    worst = largest_lean(states)
    fell = worst > 45
    rows.append(["Upright for 30 s from a 0.5° lean", "within ±1°", "Falls" if fell else f"±{worst:.2f}°", worst <= 1])
    return rows


def compare(rows_by_name):
    """Target rows of several controllers side by side."""
    header = ["Target", "Required", *rows_by_name]
    rows = []
    for same in zip(*rows_by_name.values()):
        rows.append([*same[0][:2], *(f"{r[2]}, {fg.verdict(r[3]).lower()}" for r in same)])
    return fg.table(header, rows)


def largest_catch(law, direction):
    """How far a lean in a direction (lower, upper) can grow before one is not caught.

    Steps of 2 degrees up to the first failure, then halves that gap down to a quarter of a degree.
    Larger leans are sometimes caught by luck, so they do not count.
    """

    def caught(lean):
        return np.isfinite(recovery(*run(law, leaning(*(lean * np.asarray(direction))), 4)[:2]))

    high = 2.0
    while caught(high) and high < 60:
        high += 2
    low = high - 2
    while high - low > 0.25:
        middle = (low + high) / 2
        low, high = (middle, high) if caught(middle) else (low, middle)
    return low


# Lesson 1


def lesson1():
    model = PLANT.load()
    data = mujoco.MjData(model)
    rng = np.random.default_rng(0)
    worst = 0.0
    for _ in range(1000):
        state = rng.uniform(-1, 1, 6) * [1.4, np.pi, np.pi, 3, 15, 15]
        force = rng.uniform(-20, 20, 1)
        PLANT.write(model, data, state)
        data.ctrl[:] = force
        mujoco.mj_forward(model, data)
        real = np.array([data.qacc[0], data.qacc[1], data.qacc[1] + data.qacc[2]])
        gap = np.abs(PLANT.derivatives(state, force)[3:] - real).max()
        worst = max(worst, gap / np.abs(real).max())

    class Nothing(dp.Law):
        def push(self, state, goal):
            return np.zeros(1)

    start = leaning(1, 1)
    times, states, _ = simulate(PLANT, Controller(PLANT, Nothing()), start, 4)
    alone = solve_ivp(
        lambda _, s: PLANT.derivatives(s, np.zeros(1)), (0, 4), start, t_eval=times, rtol=1e-11, atol=1e-12
    ).y.T
    gap = np.degrees(np.abs(states - alone)[:, 1:3].max(axis=1))
    passes = [
        [f"{d}°", *(f"{times[np.argmax(np.abs(states[:, i]) > d * DEGREE)]:.2f} s" for i in (1, 2))]
        for d in (10, 30, 90)
    ]
    rates, shapes = np.linalg.eig(PLANT.linearise()[0])
    modes = []
    for i in sorted(np.flatnonzero(rates.real > 0.1), key=lambda i: rates[i].real):
        rate, shape = rates[i].real, shapes[:, i].real
        modes.append([f"{rate:.2f} /s", f"{np.log(2) / rate * 1000:.0f} ms", f"{shape[2] / shape[1]:.2f}"])
    fg.write_results(
        dp.RESULTS / "lesson1_checks.md", "The model",
        f"Largest relative gap between MuJoCo's accelerations and the equations, over 1,000 random "
        f"states: {worst:.1e}",
        f"A fall from 1°, worked out by both: largest angle gap {gap[times <= 2].max():.1e}° in the first "
        f"2 s, {gap.max():.1e}° in 4 s",
        "Starting still with both rods leaning 1° the same way:",
        fg.table(["Lean passes", "Lower rod", "Upper rod"], passes),
        "The two ways it falls:",
        fg.table(["Grows at", "Doubles every", "Upper lean ÷ lower lean"], modes),
    )  # fmt: skip

    fig, axes = plt.subplots(2, 1, figsize=(8, 5), sharex=True)
    show = times <= 2
    axes[0].plot(times[show], np.degrees(states[show, 1]), color=ORANGE, lw=2, label="Lower rod")
    axes[0].plot(times[show], np.degrees(states[show, 2]), color=PURPLE, lw=2, label="Upper rod")
    axes[0].plot(times[show], np.degrees(alone[show, 1:3]), color=INK, lw=1, ls=":")
    axes[0].plot([], [], color=INK, lw=1, ls=":", label="The equations")
    axes[1].plot(times[show], states[show, 0], color=BLUE, lw=2)
    fg.style(axes[0], "Lean (degrees), no controller")
    fg.style(axes[1], "Cart position (metres)")
    fg.legend(axes[0])
    fg.save(fig, dp.RESULTS / "lesson1_fall.png")
    fg.record(PLANT, states, dp.RESULTS / "lesson1_fall.gif")


# Lesson 2


class Biased(dp.DoublePendulum):
    """The upper angle sensor always reads 0.1 degrees too much."""

    def measure(self, model, data):
        return super().measure(model, data) + np.array([0, 0, 0.1 * DEGREE])


def rail_time(law):
    """When the cart passes 1.4 m with the biased sensor, or infinity."""
    times, states, _ = run(law, np.zeros(6), 240, world=Biased())
    out = np.abs(states[:, 0]) > 1.4
    return times[np.argmax(out)] if out.any() else np.inf


PID_NAMES = {"lower": "PID on the lower rod", "upper": "PID on the upper rod", "bend": "PID on the bend"}


def lesson2():
    laws = {name: dp.Pid(PLANT, gains) for name, gains in dp.GAINS.items()}
    fig, axes = plt.subplots(2, 3, figsize=(11, 5), sharey="row")
    for column, (name, law) in enumerate(laws.items()):
        times, states, forces = run(law, leaning(1, 1), 3)
        fallen = np.abs(states[:, 1:3]).max(axis=1) > 60 * DEGREE
        show = slice(0, np.argmax(fallen) if fallen.any() else None)
        for i, colour, rod in ((1, ORANGE, "Lower rod"), (2, PURPLE, "Upper rod")):
            axes[0, column].plot(times[show], np.degrees(states[show, i]), color=colour, lw=2, label=rod)
        axes[1, column].plot(times[show], forces[show], color=GREEN, lw=1.5)
        axes[0, column].set_xlim(0, 3)
        axes[1, column].set_xlim(0, 3)
        fg.style(axes[0, column], f"{PID_NAMES[name]}: lean (degrees)")
        fg.style(axes[1, column], "Force (newtons)")
    axes[0, 0].set_ylim(-15, 15)
    fg.legend(axes[0, 2])
    fg.save(fig, dp.RESULTS / "lesson2_pid.png")

    rates = []
    for name, gains in dp.GAINS.items():
        values = (gains.p, gains.i, gains.d, gains.cart_p, gains.cart_d)
        rates.append([name.capitalize(), *(f"{v:g}" for v in values), f"{growth(PLANT, gains.watch, values):+.2f} /s"])
    times, states, _ = run(laws["lower"], leaning(0.1, 0.1), 10)
    fell = times[np.argmax(np.abs(states[:, 1:3]).max(axis=1) > 30 * DEGREE)]

    def push(_time, _model, data):
        data.qfrc_applied[0] = 1.0

    up = {"PID on the upper rod": laws["upper"], "PID on the bend": laws["bend"], "LQR (lesson 3)": Lqr(PLANT)}
    pushed, jumps, rails = [], [], []
    for law in up.values():
        _, states, _ = run(law, np.zeros(6), 20, disturb=push)
        pushed.append(f"{abs(states[-1, 0]):.3f} m" if recovery(times, states) < 20 else "Falls")
        far = 0.0
        for metres in np.arange(0.05, 1.01, 0.05):
            goal = np.array([metres, 0, 0, 0, 0, 0])
            if largest_lean(run(law, np.zeros(6), 4, goal=lambda _t, goal=goal: goal)[1]) > 45:
                break
            far = metres
        jumps.append(f"{far:.2f} m")
        t = rail_time(law)
        rails.append(f"Cart passes 1.4 m after {t:.0f} s" if np.isfinite(t) else "Still on the rail after 240 s")
    extra = [
        ["Off centre after 20 s of a steady 1 N push", *pushed],
        ["Largest jump of the wanted cart position (tried up to 1 m)", *jumps],
        ["Upper angle sensor reads 0.1° too much", *rails],
    ]
    fg.write_results(
        dp.RESULTS / "lesson2_targets.md", "PID on one angle",
        compare({PID_NAMES[name]: target_rows(law) for name, law in laws.items()}),
        "The best gains the search found. Growth is that of the worst error: it must be negative.",
        fg.table(["Watches", "P", "I", "D", "Cart P", "Cart D", "Growth"], rates),
        f"PID on the lower rod, starting at only 0.1°: past 30° after {fell:.2f} s",
        fg.table(["Other measurements", *up], extra),
    )  # fmt: skip


# Lesson 3


def lesson3():
    pid, lqr = dp.Pid(PLANT, dp.GAINS["bend"]), Lqr(PLANT)
    fig, axes = plt.subplots(3, 2, figsize=(10, 6.6), sharex=True, sharey="row")
    for column, (name, leans) in enumerate(LEANS.items()):
        for law, colours, label in ((pid, (OTHER,) * 3, "PID"), (lqr, (ORANGE, PURPLE, GREEN), "LQR")):
            times, states, forces = run(law, leaning(*leans), 2)
            for row, values in enumerate((np.degrees(states[:, 1]), np.degrees(states[:, 2]), forces)):
                axes[row, column].plot(times, values, color=colours[row], lw=1.8, label=label)
        for row, title in enumerate(("Lower rod (degrees)", "Upper rod (degrees)", "Force (newtons)")):
            fg.style(axes[row, column], f"{title}, leaning {name.lower()}" if row == 0 else title)
            fg.legend(axes[row, column])
    fg.save(fig, dp.RESULTS / "lesson3_comparison.png")

    gains = fg.table(["Gain on", "Value"], [[n, f"{k:.1f}"] for n, k in zip(PLANT.states, lqr.gains[0])])
    extra = []
    for name, leans in LEANS.items():
        way = np.sign(leans)
        extra.append([f"Largest lean caught, {name.lower()}", *(f"{largest_catch(c, way):.1f}°" for c in (pid, lqr))])
        extra.append([f"Effort to recover from 3°, {name.lower()}", *(f"{effort(run(c, leaning(*leans), 10)[2]):.2f} N²·s" for c in (pid, lqr))])
    tolerances = []
    for newtons in (1, 2, 5, 10):
        law = Lqr(PLANT, input_tolerances=[newtons])
        times, states, forces = run(law, leaning(3, 3), 10)
        tolerances.append([
            f"{newtons} N", seconds(recovery(times, states), 10), f"{np.abs(forces).max():.1f} N",
            f"{np.abs(states[:, 0]).max():.3f} m", f"{largest_catch(law, (1, 1)):.1f}°",
        ])  # fmt: skip
    fg.write_results(
        dp.RESULTS / "lesson3_targets.md", "LQR compared with PID on the bend",
        compare({"PID": target_rows(pid), "LQR": target_rows(lqr)}), gains,
        fg.table(["Other measurements", "PID", "LQR"], extra),
        "LQR with other accepted forces, from 3° the same way:",
        fg.table(["Accepted force", "Recovery", "Peak force", "Furthest cart", "Largest lean caught"], tolerances),
    )  # fmt: skip


# Lesson 4


def noisy_runs(law, filtered, noise, count=SEEDS):
    """Starting at 3 degrees: [recovered within 5 s, stayed below 45 degrees, typical lean, mean |force|]."""
    recovered, stood, leans, forces = 0, 0, [], []
    for seed in range(count):
        times, states, force = run(law, leaning(3, 3), 10, filtered, noise=noise, seed=seed)
        recovered += recovery(times, states) <= 5
        up = largest_lean(states) < 45
        stood += up
        if up:
            late = times > 5
            leans.append(np.sqrt((np.degrees(states[late, 1:3]) ** 2).mean()))
            forces.append(np.abs(force[late]).mean())
    typical = f"{np.mean(leans):.2f}°" if leans else "-"
    return [f"{recovered} of {count}", f"{stood} of {count}", typical, f"{np.mean(forces):.1f} N" if forces else "-"]


def lesson4():
    fig, axes = plt.subplots(2, 2, figsize=(10, 5), sharex=True, sharey="row")
    for column, filtered in enumerate((False, True)):
        times, states, forces = run(Lqr(PLANT), leaning(3, 3), 5, filtered, noise=1, seed=0)
        axes[0, column].plot(times, np.degrees(states[:, 1]), color=ORANGE, lw=1.5, label="Lower rod")
        axes[0, column].plot(times, np.degrees(states[:, 2]), color=PURPLE, lw=1.5, label="Upper rod")
        axes[1, column].plot(times, forces, color=GREEN, lw=0.8)
        fg.style(axes[0, column], "Lean (degrees), " + ("with the filter" if filtered else "no filter"))
        fg.style(axes[1, column], "Force (newtons)")
    fg.legend(axes[0, 1])
    fg.save(fig, dp.RESULTS / "lesson4_runs.png")

    usual = []
    for name, law in (("PID on the bend", dp.Pid(PLANT, dp.GAINS["bend"])), ("LQR", Lqr(PLANT))):
        for filtered in (False, True):
            usual.append([name, "Yes" if filtered else "No", *noisy_runs(law, filtered, 1)])
    levels = []
    for noise in (0.1, 0.3, 1, 3, 10, 20, 30):
        row = [f"{noise}×", f"{noise * 0.1:.2g}°"]
        for filtered in (False, True):
            found = noisy_runs(Lqr(PLANT), filtered, noise, 3)
            row += found[1:3]
        levels.append(row)
    held = [largest_lean(run(Lqr(PLANT), leaning(0.5, 0.5), 30, True, noise=1, seed=s)[1]) for s in range(SEEDS)]
    fg.write_results(
        dp.RESULTS / "lesson4_targets.md", "The Kalman filter",
        f"Usual sensor noise, start at 3° on both rods, {SEEDS} seeds. Recovered means within ±1° from 5 s "
        "to 10 s. Stayed up means never past 45°.",
        fg.table(["Law", "Filter", "Recovered", "Stayed up", "Typical lean after 5 s", "Average push"], usual),
        "LQR with other amounts of noise, 3 seeds each:",
        fg.table(["Noise", "On each angle", "No filter: stayed up", "Typical lean", "Filter: stayed up", "Typical lean"], levels),
        f"30 s from 0.5° with LQR and the filter: {sum(h <= 1 for h in held)} of {SEEDS} runs stay within "
        f"±1°. The largest lean of each run is ±{min(held):.2f}° to ±{max(held):.2f}°.",
    )  # fmt: skip


# Lesson 5


WORLDS = {
    "Exactly as modelled": {},
    "Upper rod 20% heavier": {"mass2": 0.18},
    "Upper rod 20% lighter": {"mass2": 0.12},
    "Lower rod 20% heavier": {"mass1": 0.24},
    "Upper rod 5% longer": {"length2": 0.42},
    "Cart 20% heavier": {"cart_mass": 0.72},
    "Cart friction 5 times higher": {"cart_damping": 0.5},
    "Hinge friction 2 times higher": {"hinge_damping": 0.002},
    "Hinge friction 5 times higher": {"hinge_damping": 0.005},
    "All masses 10% heavier": {"cart_mass": 0.66, "mass1": 0.22, "mass2": 0.165},
}


def swing(law, limit=20, **options):
    times, states, forces = run(law, dp.HANGING, limit, **options)
    return times, states, forces, recovery(times, states)


def lesson5():
    law = dp.swing_up(PLANT)
    times, states, forces, found = swing(law)
    end = law.times[-1] + 1.5
    show = times <= end
    fig, axes = plt.subplots(3, 1, figsize=(8, 6.8), sharex=True)
    plan = np.unwrap(law.states[:, 1:3], axis=0)
    real = np.unwrap(states[:, 1:3], axis=0)
    real += 2 * np.pi * np.round((plan[0] - real[0]) / (2 * np.pi))
    for i, colour, name in ((0, ORANGE, "Lower rod"), (1, PURPLE, "Upper rod")):
        axes[0].plot(times[show], np.degrees(real[show, i]), color=colour, lw=2, label=name)
        axes[0].plot(law.times, np.degrees(plan[:, i]), color=INK, lw=1, ls=":")
    axes[1].plot(times[show], states[show, 0], color=BLUE, lw=2)
    axes[1].plot(law.times, law.states[:, 0], color=INK, lw=1, ls=":")
    axes[2].plot(times[show], forces[show], color=GREEN, lw=1.5)
    axes[2].plot(law.times, law.inputs[:, 0], color=INK, lw=1, ls=":", label="The plan")
    for ax, title in zip(axes, ("Angle (degrees)", "Cart position (metres)", "Force (newtons)")):
        fg.style(ax, title)
    fg.legend(axes[0])
    fg.legend(axes[2])
    fg.save(fig, dp.RESULTS / "lesson5_swing_up.png")
    fg.record(PLANT, states[show], dp.RESULTS / "lesson5_swing_up.gif")

    rows = []
    for name, changes in WORLDS.items():
        world = dp.DoublePendulum(replace(PLANT.params, **changes))
        cells = []
        for feedback, filtered in ((False, False), (True, False), (True, True)):
            law.feedback = feedback
            cells.append(seconds(swing(law, world=world, filtered=filtered)[3], 20))
        rows.append([name, *cells])
    law.feedback = True

    noisy = []
    for noise, filtered in ((0.1, False), (1, False), (1, True), (2, True), (3, True), (5, True)):
        up, first, settled = 0, 0, 0
        for seed in range(SEEDS if noise == 1 else 5):
            t, s, _, _ = swing(law, 15 + 3, noise=noise, filtered=filtered, seed=seed)
            lean = np.degrees(np.abs(s[:, 1:3]).max(axis=1))
            first += lean[(t > law.times[-1] + 1) & (t < law.times[-1] + 3)].max() < 20
            up += lean[t > 15].max() < 20
            settled += lean[t > 15].max() < 1
        count = seed + 1
        noisy.append([f"{noise}×", "Yes" if filtered else "No", *(f"{n} of {count}" for n in (first, up, settled))])

    rng = np.random.default_rng(1)
    wild = []
    for _ in range(10):
        start = rng.uniform(-1, 1, 6) * [1, np.pi, np.pi, 2, 10, 10]
        wild.append(recovery(*run(law, start, 40)[:2]))
    fg.write_results(
        dp.RESULTS / "lesson5_targets.md", "Swinging up",
        fg.table(["Target", "Required", "Measured", "Result"],
                 [["Swing up from hanging and stay within ±1°", "within 15 s", seconds(found, 20), fg.verdict(found <= 15)]]),
        fg.table(["The plan and the run", "Plan", "Run"], [
            ["Duration", f"{law.times[-1] + PLANT.period:.1f} s", "-"],
            ["Peak force", f"{np.abs(law.inputs).max():.1f} N", f"{np.abs(forces).max():.1f} N"],
            ["Effort", f"{(law.inputs**2).sum() * PLANT.period:.1f} N²·s", f"{effort(forces):.1f} N²·s"],
            ["Furthest from the centre", f"{np.abs(law.states[:, 0]).max():.2f} m", f"{np.abs(states[:, 0]).max():.2f} m"],
        ]),
        "Settling time when the simulated system differs from the model, and the controller is not told:",
        fg.table(["System", "No feedback", "Feedback", "Feedback and filter"], rows),
        "With sensor noise. Up means both rods within 20°. The first column is 1 s to 3 s after the plan ends.",
        fg.table(["Noise", "Filter", "Up at the first try", "Up after 15 s", "Within ±1° after 15 s"], noisy),
        f"From 10 random starts, spinning at up to 10 rad/s: up and settled in {sum(np.isfinite(wild))} of 10 "
        f"within 40 s, after {np.min(wild):.1f} s at best and {np.max(wild):.1f} s at worst.",
    )  # fmt: skip


# Lesson 6


def lqr_map(law, widest=30, points=121, seconds_=4.0):
    """Which leans LQR catches, on the equations of motion alone: thousands of runs at once."""
    side = np.linspace(-widest, widest, points)
    lower, upper = np.meshgrid(side, side)
    state = np.zeros((6, lower.size))
    state[1], state[2] = lower.ravel() * DEGREE, upper.ravel() * DEGREE
    alive = np.ones(lower.size, dtype=bool)
    with np.errstate(all="ignore"):
        for _ in range(round(seconds_ / PLANT.period)):
            force = np.clip(-law.gains @ state, -PLANT.limits[0], PLANT.limits[0])
            state = PLANT.step(state, force, PLANT.period)
            alive &= (np.abs(state[0]) < dp.RAIL) & (np.abs(state[1:3]).max(axis=0) < np.pi / 2)
            state[:, ~alive] = 0
    caught = alive & (np.abs(state[1:3]).max(axis=0) < DEGREE)
    return side, caught.reshape(lower.shape)


class Timed(Mpc):
    def reset(self):
        super().reset()
        self.took = []

    def plan(self, state, goal):
        began = time.perf_counter()
        found = super().plan(state, goal)
        self.took.append(time.perf_counter() - began)
        return found


def lesson6():
    lqr, mpc = Lqr(PLANT), Timed(PLANT)
    side, caught = lqr_map(lqr)
    turns = np.radians(np.arange(0, 180, 15))
    edges = {}
    for name, law in (("LQR", lqr), ("MPC", mpc)):
        reach = np.array([largest_catch(law, (np.cos(a), np.sin(a))) for a in turns])
        edges[name] = np.array([np.r_[reach * f(turns), -reach * f(turns)] for f in (np.cos, np.sin)])
    fig, ax = plt.subplots(figsize=(6, 5.6))
    ax.contourf(side, side, caught, levels=[0.5, 1.5], colors=["#dbe7f5"])
    for name, colour in (("LQR", BLUE), ("MPC", ORANGE)):
        ax.plot(*np.c_[edges[name], edges[name][:, :1]], "o-", color=colour, ms=4, lw=1.5, label=f"{name}, in MuJoCo")
    fg.style(ax, "Leans that are caught, starting still at the centre")
    ax.set_ylabel("Upper rod (degrees)", fontsize=9, color=MUTED)
    ax.set_aspect("equal")
    fg.legend(ax, loc="upper left")
    fg.save(fig, dp.RESULTS / "lesson6_catch_map.png", "Lower rod (degrees)")

    rail = []
    for cart, lean in ((0.9, 4), (1.1, 4), (1.2, 4), (1.3, 3)):
        cells = []
        for law in (lqr, mpc):
            times, states, _ = run(law, leaning(lean, lean, cart), 5)
            furthest = np.abs(states[:, 0]).max()
            cells.append("Hits the end" if furthest >= dp.RAIL else f"{furthest:.3f} m")
        rail.append([f"{cart} m, {lean}°", *cells])
    fig, axes = plt.subplots(2, 1, figsize=(8, 4.8), sharex=True)
    for law, colour, name in ((lqr, OTHER, "LQR"), (mpc, BLUE, "MPC")):
        times, states, _ = run(law, leaning(4, 4, 1.2), 3)
        axes[0].plot(times, states[:, 0], color=colour, lw=2, label=name)
        axes[1].plot(times, np.degrees(states[:, 2]), color=OTHER if name == "LQR" else PURPLE, lw=2, label=name)
    axes[0].axhline(PLANT.state_limits[0], color=MUTED, lw=1, ls="--")
    axes[0].axhline(dp.RAIL, color=INK, lw=1)
    fg.style(axes[0], "Cart position (metres): MPC's limit dashed, the end of the rail solid")
    fg.style(axes[1], "Upper rod (degrees)")
    axes[1].set_ylim(-30, 30)
    for ax in axes:
        fg.legend(ax)
    fg.save(fig, dp.RESULTS / "lesson6_rail_end.png")

    ahead = []
    for horizon in (0.02, 0.1, 0.2, 0.5, 1.0):
        law = Timed(PLANT, horizon=horizon)
        reach = [largest_catch(law, way) for way in ((1, 1), (1, -1))]
        times, states, _ = run(law, leaning(4, 4, 1.2), 4)
        took = np.array(law.took) * 1000
        ahead.append([
            f"{horizon} s", *(f"{r:.1f}°" for r in reach),
            "Hits the end" if np.abs(states[:, 0]).max() >= dp.RAIL else f"{np.abs(states[:, 0]).max():.3f} m",
            f"{np.median(took):.2f} ms", f"{took.max():.1f} ms",
        ])  # fmt: skip
    extra = [
        ["Largest lean caught, same way", *(f"{largest_catch(c, (1, 1)):.1f}°" for c in (lqr, mpc))],
        ["Largest lean caught, opposite ways", *(f"{largest_catch(c, (1, -1)):.1f}°" for c in (lqr, mpc))],
        ["Largest lean caught, lower rod only", *(f"{largest_catch(c, (1, 0)):.1f}°" for c in (lqr, mpc))],
        ["Largest lean caught, upper rod only", *(f"{largest_catch(c, (0, 1)):.1f}°" for c in (lqr, mpc))],
        ["Effort to recover from 3°, same way", *(f"{effort(run(c, leaning(3, 3), 10)[2]):.2f} N²·s" for c in (lqr, mpc))],
        [f"Usual noise with the filter: recovered in {SEEDS} runs", *(noisy_runs(c, True, 1)[0] for c in (lqr, mpc))],
    ]
    fg.write_results(
        dp.RESULTS / "lesson6_targets.md", "MPC compared with LQR",
        compare({"LQR": target_rows(lqr), "MPC": target_rows(mpc)}),
        fg.table(["Other measurements", "LQR", "MPC"], extra),
        f"Furthest the cart gets. MPC was told to stay within {PLANT.state_limits[0]} m. The rail ends at {dp.RAIL} m.",
        fg.table(["Start: cart, outward lean of both rods", "LQR", "MPC"], rail),
        "How far ahead MPC plans. The cart column starts at 1.2 m, both rods leaning 4° outwards. Times are "
        "from one PC and change from run to run.",
        fg.table(["Look-ahead", "Caught, same way", "Caught, opposite", "Furthest cart", "Typical plan", "Slowest plan"], ahead),
    )  # fmt: skip


# Lessons 7 and 8


def learned(task):
    """The policy trained on the dashboard, or None."""
    path = dp.RESULTS / f"policy_{task}.npz"
    return Learned(PLANT, Policy.load(PLANT, path)) if path.exists() else None


def swing_cell(law):
    found = swing(law)[3]
    return f"{seconds(found, 20)}, {fg.verdict(found <= 15).lower()}"


def lesson7():
    balance, up = learned("balance"), learned("swing-up")
    rows = [[*r[:2], "Not trained yet"] for r in target_rows(Lqr(PLANT))]
    if balance:
        rows = [[*r[:2], f"{r[2]}, {fg.verdict(r[3]).lower()}"] for r in target_rows(balance)]
    rows.append(["Swing up and stay within ±1°", "within 15 s", swing_cell(up) if up else "Not trained yet"])
    fg.write_results(
        dp.RESULTS / "lesson7_targets.md", "Reinforcement learning",
        fg.table(["Target", "Required", "Learned policy"], rows),
    )  # fmt: skip


def lesson8():
    laws = {
        **{f"PID, {name}": dp.Pid(PLANT, gains) for name, gains in dp.GAINS.items()}, "LQR": Lqr(PLANT),
        "MPC": Mpc(PLANT), "Learned": learned("balance"),
    }  # fmt: skip
    header, rows = ["Test", *laws], []
    found = {name: target_rows(law) if law else None for name, law in laws.items()}
    for i, (test, required, *_) in enumerate(found["LQR"]):
        rows.append([f"{test} ({required})", *(f"{r[i][2]}, {fg.verdict(r[i][3]).lower()}" if r else "Not trained yet" for r in found.values())])
    for title, way in (("Largest lean caught, same way", (1, 1)), ("Largest lean caught, opposite ways", (1, -1))):
        rows.append([title, *(f"{largest_catch(law, way):.1f}°" if law else "Not trained yet" for law in laws.values())])
    rows.append(["Usual noise, no filter: recovered", *(noisy_runs(law, False, 1, 10)[0] if law else "Not trained yet" for law in laws.values())])
    rows.append(["Usual noise, filter: recovered", *(noisy_runs(law, True, 1, 10)[0] if law else "Not trained yet" for law in laws.values())])

    planned, up = dp.swing_up(PLANT), learned("swing-up")
    swings = [["Swing up and stay within ±1° (within 15 s)", swing_cell(planned), swing_cell(up) if up else "Not trained yet"]]
    fg.write_results(
        dp.RESULTS / "lesson8_summary.md", "Every method on the same tests",
        fg.table(header, rows), fg.table(["Test", "Plan with feedback", "Learned"], swings),
    )  # fmt: skip

    def knock(now, _model, data):
        data.qfrc_applied[0] = 25.0 if 1 <= now < 1.4 else 0.0

    times, states, _ = run(planned, np.zeros(6), 22, disturb=knock)
    again = recovery(times, states)
    print(f"Lesson 8 video: knocked over at 1 s, balanced again after {again:.2f} s")
    until = min(again + 1, 22) if np.isfinite(again) else 22
    fg.record(PLANT, states[times <= until], dp.RESULTS / "lesson8_knocked_over.gif", every=3, size=(216, 384))


LESSONS = [lesson1, lesson2, lesson3, lesson4, lesson5, lesson6, lesson7, lesson8]


def one(number):
    began = time.perf_counter()
    LESSONS[number - 1]()
    print(f"Lesson {number} took {time.perf_counter() - began:.0f} s", flush=True)


if __name__ == "__main__":
    chosen = [int(n) for n in sys.argv[1:]]
    if chosen:
        for number in chosen:
            one(number)
    else:
        with ProcessPoolExecutor(max_workers=2) as pool:
            list(pool.map(one, (6, 5, 4, 8, 2, 3, 1, 7)))
