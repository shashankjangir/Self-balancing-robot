"""Plot styling, tables and videos shared by the lesson scripts."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import mujoco
from PIL import Image

import cart_pendulum as cp

RESULTS = Path(__file__).with_name("results")
FPS = 25
INK, MUTED, GRID = "#191919", "#666666", "#e7e7e7"
POLE, CART, FORCE = "#d9541e", "#1f6fd0", "#00806a"  # as in the 3D view and the dashboard
OTHER = "#a3a3a3"  # whatever a coloured line is compared with


def style(ax, title=""):
    ax.set_title(title, loc="left", fontsize=10, color=INK)
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.tick_params(colors=MUTED, length=0, labelsize=9)
    ax.spines[:].set_visible(False)


def finish(fig, name, time_axis, xlabel="Time (seconds)"):
    time_axis.set_xlabel(xlabel, fontsize=9, color=MUTED)
    fig.tight_layout()
    fig.savefig(RESULTS / f"{name}.png", dpi=140)
    plt.close(fig)


def record(states, name):
    """A looping GIF of a run, from its states at every 1 ms step."""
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
        RESULTS / f"{name}.gif", save_all=True, append_images=frames[1:],
        duration=1000 // FPS, loop=0, optimize=True,
    )  # fmt: skip


def table(header, rows):
    """A Markdown table."""
    lines = [header, ["---"] * len(header), *rows]
    return "\n".join("| " + " | ".join(map(str, line)) + " |" for line in lines)


def write_results(name, title, *parts):
    script = name.split("_")[0]
    text = "\n\n".join([f"# {title}", f"Simulated. Written by the {script} script.", *parts])
    (RESULTS / f"{name}.md").write_text(text + "\n", encoding="utf-8")
    print(text)


def verdict(passed):
    return "Pass" if passed else "Fail"
