"""Lesson 4: balance with noisy sensors, with and without a Kalman filter. Writes to results/."""

from concurrent.futures import ProcessPoolExecutor

import matplotlib.pyplot as plt
import numpy as np

import cart_pendulum as cp
import drawing
from drawing import FORCE, INK, MUTED, OTHER, POLE, style
from kalman import LqrKalman
from lqr import Lqr
from pid import Pid
from trials import Noise, furthest_cart, recovery_time, simulate

SEEDS = range(20)
CONTROLLERS = {"PID": Pid, "LQR": Lqr, "LQR and Kalman filter": LqrKalman}


class Watched(LqrKalman):
    """Writes down what the sensors said and what the filter made of it."""

    def reset(self):
        super().reset()
        self.log = []

    def force(self, x, theta):
        push = super().force(x, theta)
        self.log.append([x, theta, *self.filter.estimate])
        return push


def plot_estimates():
    """Angle and pole speed over one second: true, worked out from the sensor, and filtered."""
    controller = Watched()
    times, states, _ = simulate(controller, 10, 3, noise=Noise())
    log = np.array(controller.log)
    when = np.arange(len(log)) * cp.PERIOD
    differences = np.diff(log[:, 1], prepend=log[0, 1]) / cp.PERIOD
    fig, axes = plt.subplots(2, 1, figsize=(8, 5.4), sharex=True)
    for ax, raw, truth, filtered in (
        (axes[0], log[:, 1], states[:, 1], log[:, 3]),
        (axes[1], differences, states[:, 3], log[:, 5]),
    ):
        ax.plot(when, np.degrees(raw), ".", color=OTHER, ms=3, label="From the sensor alone")
        ax.plot(when, np.degrees(filtered), color=POLE, lw=2, label="Kalman filter")
        ax.plot(times, np.degrees(truth), color=INK, lw=1.2, ls="--", label="True")
    style(axes[0], "Pole angle (degrees)")
    style(axes[1], "Pole speed (degrees per second)")
    axes[0].legend(frameon=False, fontsize=9, labelcolor=INK)
    axes[0].set_xlim(0, 1.5)
    drawing.finish(fig, "lesson4_estimates", axes[1])
    settled = when > 0.2
    true_speed = states[:: round(cp.PERIOD / 0.001), 3]
    errors = [np.degrees(np.std((v - true_speed)[settled])) for v in (differences, log[:, 5])]
    return errors


def plot_runs():
    fig, axes = plt.subplots(2, 3, figsize=(10, 4.8), sharex=True, sharey="row")
    for column, (name, make) in enumerate(CONTROLLERS.items()):
        times, states, forces = simulate(make(), 10, 5, noise=Noise())
        axes[0, column].plot(times, np.degrees(states[:, 1]), color=POLE, lw=1.6)
        axes[1, column].plot(times, forces, color=FORCE, lw=0.8)
        style(axes[0, column])
        style(axes[1, column])
        axes[0, column].set_title(name, loc="left", fontsize=11, color=INK)
        axes[1, column].set_xlabel("Time (seconds)", fontsize=9, color=MUTED)
    axes[0, 0].set_ylim(-30, 30)
    axes[0, 0].set_ylabel("True pole angle (degrees)", fontsize=9, color=MUTED)
    axes[1, 0].set_ylabel("Force (newtons)", fontsize=9, color=MUTED)
    fig.suptitle("The same noisy sensors, three controllers", x=0.012, ha="left", fontsize=12, color=INK)
    drawing.finish(fig, "lesson4_runs", axes[1, 1])


def one_seed(job):
    name, noise, seed = job
    controller = CONTROLLERS[name]()
    return (
        recovery_time(controller, noise=noise, seed=seed),
        furthest_cart(controller, noise=noise, seed=seed),
    )


def write_tables(speed_errors):
    """Both targets, with 20 different sets of random noise for each controller."""
    conditions = [(name, Noise()) for name in CONTROLLERS]
    conditions.append(("LQR and Kalman filter", Noise(0.004, 1.0)))
    jobs = [(name, noise, seed) for name, noise in conditions for seed in SEEDS]
    with ProcessPoolExecutor(max_workers=4) as pool:
        found = np.array(list(pool.map(one_seed, jobs, chunksize=5)))
    rows = []
    for (name, noise), results in zip(conditions, found.reshape(len(conditions), -1, 2)):
        recovery, cart = results.T
        worst = f"{recovery.max():.2f} s" if np.isfinite(recovery.max()) else "never upright"
        rows.append([
            name, f"{noise.angle}°, {noise.position * 1000:.0f} mm",
            f"{(recovery <= 3).sum()} of {len(SEEDS)}", worst,
            f"{(cart <= 0.05).sum()} of {len(SEEDS)}", f"±{cart.max():.3f} m",
        ])  # fmt: skip
    drawing.write_results(
        "lesson4_targets", "Balancing with noisy sensors",
        drawing.table(["Controller", "Sensor noise", "Recovers in 3 s", "Slowest",
                       "Holds ±0.05 m", "Furthest"], rows),
        drawing.table(["Pole speed worked out by", "Typical error"],
                      [["Differences of the sensor", f"{speed_errors[0]:.0f}°/s"],
                       ["Kalman filter", f"{speed_errors[1]:.1f}°/s"]]),
    )  # fmt: skip


if __name__ == "__main__":
    write_tables(plot_estimates())
    plot_runs()
    drawing.record(simulate(LqrKalman(), 10, 4, noise=Noise())[1], "lesson4_kalman")
