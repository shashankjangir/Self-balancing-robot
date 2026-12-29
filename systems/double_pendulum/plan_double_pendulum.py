"""Works out the swing-up with common/planning.py, from many first guesses, and saves the gentlest.

    python plan_double_pendulum.py    takes about half an hour with 2 processes
"""

from concurrent.futures import ProcessPoolExecutor

import numpy as np

import double_pendulum as dp

planning = dp.planning
PIECES = 120
PLAN_FORCE = 14.0  # N, leaving 6 N of the motor for corrections
PLAN_TRAVEL = 1.0  # m each way, leaving 0.5 m of rail
DURATIONS = (2.5, 3.0, 3.5, 4.0, 5.0)  # s


def first_guess(seed, duration):
    """Both rods turn from hanging to upright, with random swings on the way."""
    rng = np.random.default_rng(seed)
    along = np.linspace(0, 1, PIECES + 1)
    end = np.array([0, *(2 * np.pi * rng.integers(0, 2, 2)), 0, 0, 0])  # either way round
    states = np.linspace(dp.HANGING, end, PIECES + 1).T
    for i in (1, 2):
        states[i] += rng.uniform(0, 2) * np.sin(2 * np.pi * rng.integers(1, 4) * along)
    states[3:] = np.gradient(states[:3], duration / PIECES, axis=1)
    turns = rng.uniform(0.5, 1.5) * duration / 2
    force = rng.uniform(-6, 6) * np.sin(2 * np.pi * turns * along + rng.uniform(0, 6))
    return end, (states, force[None])


def attempt(job):
    seed, duration = job
    end, guess = first_guess(seed, duration)
    try:
        return planning.optimise(
            dp.DoublePendulum(), dp.HANGING, end, duration, PIECES,
            [PLAN_FORCE], {0: PLAN_TRAVEL}, guess,
        )  # fmt: skip
    except RuntimeError:
        return None


def effort(motion):
    """Force squared, added up over time (N^2 s)."""
    times, _, inputs = motion
    return float((inputs**2).sum() * times[1])


def best_plan(seeds=range(12)):
    jobs = [(seed, duration) for duration in DURATIONS for seed in seeds]
    best = None
    with ProcessPoolExecutor(max_workers=2) as pool:
        for (seed, duration), motion in zip(jobs, pool.map(attempt, jobs)):
            if motion is None:
                print(f"{duration} s, guess {seed}: nothing found", flush=True)
                continue
            _, states, inputs = motion
            print(
                f"{duration} s, guess {seed}: effort {effort(motion):.1f} N^2 s, "
                f"peak {np.abs(inputs).max():.1f} N, cart {np.abs(states[0]).max():.2f} m, "
                f"ends at {np.round(states[1:3, -1] / np.pi).astype(int)} half turns",
                flush=True,
            )
            if best is None or effort(motion) < effort(best):
                best = motion
                planning.save(dp.PLAN_PATH, dp.DoublePendulum(), *best)
    return best


if __name__ == "__main__":
    best_plan()
