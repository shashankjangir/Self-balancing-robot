"""Lesson 1: let the pole fall with no controller. Writes a GIF and a plot to results/."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import mujoco
import numpy as np
from PIL import Image
from scipy.integrate import solve_ivp

import cart_pendulum as cp

RESULTS = Path(__file__).with_name("results")
START_ANGLE = np.radians(1)
DURATION = 4.0
FPS = 25

RESULTS.mkdir(exist_ok=True)
model = cp.load_model()
data = mujoco.MjData(model)
data.qpos[1] = START_ANGLE

times, states, frames = [], [], []
steps_per_frame = round(1 / FPS / model.opt.timestep)
with mujoco.Renderer(model, 270, 480) as renderer:
    for step in range(round(DURATION / model.opt.timestep) + 1):
        times.append(data.time)
        states.append(np.concatenate([data.qpos, data.qvel]))
        if step % steps_per_frame == 0:
            mujoco.mj_forward(model, data)  # refresh drawn positions for the current state
            renderer.update_scene(data, camera="side")
            frames.append(Image.fromarray(renderer.render()))
        mujoco.mj_step(model, data)
times, states = np.array(times), np.array(states)

frames[0].save(
    RESULTS / "lesson1_fall.gif", save_all=True, append_images=frames[1:],
    duration=1000 // FPS, loop=0, optimize=True,
)

solved = solve_ivp(
    lambda _, s: cp.derivatives(s), (0, times[-1]), states[0],
    t_eval=np.linspace(0, times[-1], 41), rtol=1e-10, atol=1e-12,
)

INK, MUTED, GRID = "#191919", "#666666", "#e7e7e7"
fig, axes = plt.subplots(2, 1, figsize=(8, 5.6), sharex=True, facecolor="#ffffff")
panels = [
    (axes[0], "Pole angle from upright (degrees)", np.degrees(states[:, 1]), np.degrees(solved.y[1])),
    (axes[1], "Cart position (metres)", states[:, 0], solved.y[0]),
]
for ax, title, simulated, equations in panels:
    ax.plot(times, simulated, color="#257de0", lw=2, label="MuJoCo simulation")
    ax.plot(solved.t, equations, "o", color="#f47230", ms=6, mec="#ffffff", mew=1,
            label="Hand-derived equations")
    ax.set_title(title, loc="left", fontsize=10, color=INK)
    ax.set_facecolor("#ffffff")
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.tick_params(colors=MUTED, length=0)
    ax.spines[:].set_visible(False)
axes[0].set_yticks([0, 90, 180, 270, 360])
axes[1].set_xlabel("Time (seconds)", color=MUTED)
handles, labels = axes[0].get_legend_handles_labels()
fig.legend(handles, labels, loc="upper right", ncols=2, frameon=False, fontsize=9, labelcolor=MUTED)
fig.suptitle("No controller, starting 1° from upright", x=0.012, ha="left", fontsize=12, color=INK)
fig.tight_layout()
fig.savefig(RESULTS / "lesson1_fall.png", dpi=150)

angle = np.degrees(states[:, 1])
growth = np.linalg.eigvals(cp.upright_matrix()).real.max()
gap = np.abs(states[::100] - solved.y.T).max(axis=0)
print(f"Growth rate near upright: {growth:.2f} per second (doubles every {np.log(2) / growth:.3f} s)")
for limit in (10, 30, 90):
    print(f"Tilt passes {limit} degrees at {times[np.argmax(angle > limit)]:.3f} s")
print(f"Largest tilt: {angle.max():.1f} degrees; cart range {states[:, 0].min():.3f} to {states[:, 0].max():.3f} m")
print(f"Largest gap to the equations: {np.degrees(gap[1]):.1e} degrees, {gap[0]:.1e} m")
