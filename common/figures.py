"""Plot styling, tables and videos for the lesson scripts of every system."""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import mujoco
from PIL import Image

FPS = 25
INK, MUTED, GRID = "#191919", "#666666", "#e7e7e7"
ORANGE, BLUE, GREEN = "#d9541e", "#1f6fd0", "#00806a"  # lean, position, input
PURPLE = "#8a4fc4"  # a second lean
OTHER = "#a3a3a3"  # whatever a coloured line is compared with


def style(ax, title=""):
    ax.set_title(title, loc="left", fontsize=10, color=INK)
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.tick_params(colors=MUTED, length=0, labelsize=9)
    ax.spines[:].set_visible(False)


def legend(ax, **options):
    ax.legend(frameon=False, fontsize=9, labelcolor=INK, **options)


def save(fig, path, xlabel="Time (seconds)"):
    for ax in fig.axes:
        if ax.get_subplotspec().is_last_row():
            ax.set_xlabel(xlabel, fontsize=9, color=MUTED)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def record(plant, states, path, camera="side", size=(270, 480), every=1):
    """A looping GIF of a run, from its states at every 1 ms step. `every` skips frames."""
    model = plant.load()
    data = mujoco.MjData(model)
    frames = []
    with mujoco.Renderer(model, *size) as renderer:
        for state in states[:: round(every / FPS / model.opt.timestep)]:
            plant.write(model, data, state)
            mujoco.mj_forward(model, data)
            renderer.update_scene(data, camera=camera)
            frames.append(Image.fromarray(renderer.render()))
    frames[0].save(
        path, save_all=True, append_images=frames[1:], duration=1000 * every // FPS, loop=0,
        optimize=True,
    )  # fmt: skip


def table(header, rows):
    """A Markdown table."""
    lines = [header, ["---"] * len(header), *rows]
    return "\n".join("| " + " | ".join(map(str, line)) + " |" for line in lines)


def write_results(path, title, *parts):
    text = "\n\n".join([f"# {title}", "Simulated. Written by the lesson script.", *parts])
    path.write_text(text + "\n", encoding="utf-8")
    print(f"{title}: written to {path.name}", flush=True)


def verdict(passed):
    return "Pass" if passed else "Fail"
