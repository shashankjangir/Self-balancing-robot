"""Draws the block diagrams in the lesson notes. Writes SVG files to results/."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyBboxPatch, Rectangle

RESULTS = Path(__file__).with_name("results")
INK, MUTED, FILL = "#191919", "#5c5c5c", "#f3f6f9"
POLE, CART, FORCE = "#d9541e", "#1f6fd0", "#00806a"  # signals, as in the plots and dashboard
RADIUS = 0.2  # of a summing junction


class Diagram:
    """A drawing surface measured in inches, with y pointing up."""

    def __init__(self, width, height):
        self.fig = plt.figure(figsize=(width, height), facecolor="white")
        self.ax = self.fig.add_axes((0, 0, 1, 1))
        self.ax.set_xlim(0, width)
        self.ax.set_ylim(0, height)
        self.ax.axis("off")

    def text(self, x, y, text, colour=INK, size=11, ha="center", va="center"):
        self.ax.text(x, y, text, color=colour, fontsize=size, ha=ha, va=va, zorder=5)

    def block(self, x, y, text, width=0.9, height=0.6, size=12):
        """A box centred on (x, y)."""
        corner = (x - width / 2, y - height / 2)
        self.ax.add_patch(
            Rectangle(corner, width, height, facecolor=FILL, edgecolor=INK, lw=1.3, zorder=3)
        )
        self.text(x, y, text, size=size)

    def limit(self, x, y, text):
        """A saturation block: the output follows the input, up to a limit."""
        self.block(x, y, "", 0.8, 0.6)
        self.ax.plot([x - 0.3, x - 0.12, x + 0.12, x + 0.3], [y - 0.17, y - 0.17, y + 0.17, y + 0.17],
                     color=INK, lw=1.5, zorder=4)  # fmt: skip
        self.text(x, y - 0.47, text, MUTED, 9.5)

    def add(self, x, y, **signs):
        """A summing junction. Signs sit beside the arrows: left, above or below."""
        self.ax.add_patch(Circle((x, y), RADIUS, facecolor="white", edgecolor=INK, lw=1.3, zorder=3))
        self.text(x, y, r"$\Sigma$", size=11)
        spots = {"left": (-0.33, 0.15), "above": (0.15, 0.34), "below": (0.15, -0.34)}
        for side, sign in signs.items():
            dx, dy = spots[side]
            self.text(x + dx, y + dy, {"+": "+", "-": "−"}[sign], size=12)

    def wire(self, *points, colour=INK, arrow=True, dashed=False):
        """A signal through the given points, with an arrow at the end."""
        xs, ys = zip(*points)
        self.ax.plot(xs, ys, color=colour, lw=1.6, ls="--" if dashed else "-", zorder=2,
                     solid_joinstyle="round")  # fmt: skip
        if arrow:
            (x0, y0), (x1, y1) = points[-2:]
            length = ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5
            before = (x1 - 0.05 * (x1 - x0) / length, y1 - 0.05 * (y1 - y0) / length)
            self.ax.annotate(
                "", points[-1], before,
                arrowprops={"arrowstyle": "-|>", "color": colour, "lw": 1.6, "shrinkA": 0,
                            "shrinkB": 0, "mutation_scale": 13}, zorder=2,
            )  # fmt: skip

    def tap(self, x, y, colour=INK):
        """A dot where one signal goes to two places."""
        self.ax.add_patch(Circle((x, y), 0.05, color=colour, zorder=4))

    def group(self, x0, y0, x1, y1, title):
        self.ax.add_patch(
            FancyBboxPatch((x0, y0), x1 - x0, y1 - y0, boxstyle="round,pad=0,rounding_size=0.12",
                           facecolor="none", edgecolor="#9aa7b4", lw=1.2, ls=(0, (5, 4)), zorder=1)
        )  # fmt: skip
        self.text(x0 + 0.12, y1 - 0.18, title, MUTED, 10, ha="left")

    def save(self, name):
        self.fig.savefig(RESULTS / f"{name}.svg", metadata={"Date": None})
        self.fig.savefig(RESULTS / f"{name}.png", dpi=110) if PREVIEW else None
        plt.close(self.fig)


PREVIEW = False


def open_loop():
    d = Diagram(6.4, 1.6)
    d.wire((0.9, 0.8), (2.2, 0.8), colour=FORCE)
    d.text(1.45, 1.02, r"force $F$", FORCE)
    d.block(3.2, 0.8, "Cart and pole", 2.0, 1.0)
    d.wire((4.2, 1.05), (5.4, 1.05), colour=POLE)
    d.text(4.85, 1.27, r"angle $\theta$", POLE)
    d.wire((4.2, 0.55), (5.4, 0.55), colour=CART)
    d.text(4.85, 0.32, r"position $x$", CART)
    d.save("diagram_open_loop")


def textbook_pid():
    d = Diagram(9.2, 3.5)
    y = 2.05
    d.text(0.55, y + 0.22, r"wanted $r$")
    d.wire((0.2, y), (1.3, y))
    d.add(1.5, y, left="+", below="-")
    d.wire((1.7, y), (2.5, y), arrow=False)
    d.text(2.1, y + 0.22, r"error $e$")
    d.tap(2.5, y)
    for dy, gain, term in ((0.95, r"$K_p$", "P"), (0, r"$\dfrac{K_i}{s}$", "I"), (-0.95, r"$K_d\,s$", "D")):
        d.wire((2.5, y), (2.5, y + dy), (3.3, y + dy))
        d.block(3.8, y + dy, gain, 1.0, 0.7)
        d.text(4.5, y + dy + 0.2, term, MUTED, 10)
    d.wire((4.3, y + 0.95), (5.3, y + 0.95), (5.3, y + RADIUS))
    d.wire((4.3, y), (5.1, y))
    d.wire((4.3, y - 0.95), (5.3, y - 0.95), (5.3, y - RADIUS))
    d.add(5.3, y, left="+", above="+", below="+")
    d.wire((5.5, y), (6.4, y))
    d.text(5.95, y + 0.22, r"action $u$")
    d.block(7.1, y, "System", 1.4, 0.8)
    d.wire((7.8, y), (9.0, y))
    d.text(8.5, y + 0.22, r"measured $y$")
    d.tap(8.3, y)
    d.wire((8.3, y), (8.3, 0.4), (1.5, 0.4), (1.5, y - RADIUS))
    d.save("diagram_pid")


def angle_loop():
    d = Diagram(10.4, 2.9)
    y = 1.95
    d.text(0.72, y + 0.22, r"wanted $\theta = 0$", POLE)
    d.wire((0.2, y), (1.5, y), colour=POLE)
    d.add(1.7, y, left="-", below="+")
    d.wire((1.9, y), (2.6, y), colour=POLE)
    d.block(3.05, y, r"$K_p$")
    d.wire((3.5, y), (4.4, y), colour=FORCE)
    d.add(4.6, y, left="+", below="+")
    d.wire((4.8, y), (5.4, y), colour=FORCE)
    d.limit(5.8, y, "±10 N")
    d.wire((6.2, y), (7.2, y), colour=FORCE)
    d.text(6.65, y + 0.22, r"force $F$", FORCE)
    d.block(8.1, y, "Cart and pole", 1.8, 1.0)
    d.wire((9.0, y + 0.3), (10.2, y + 0.3), colour=CART, dashed=True)
    d.text(9.65, y + 0.52, r"$x$, not used", CART)
    d.wire((9.0, y - 0.2), (10.2, y - 0.2), colour=POLE)
    d.text(9.95, y - 0.42, r"$\theta$", POLE)
    d.tap(9.5, y - 0.2, POLE)
    d.wire((9.5, y - 0.2), (9.5, 0.4), (1.7, 0.4), (1.7, y - RADIUS), colour=POLE)
    d.tap(4.6, 0.4, POLE)
    d.wire((4.6, 0.4), (4.6, 0.65), colour=POLE)
    d.block(4.6, 0.95, r"$K_d\,s$")
    d.wire((4.6, 1.25), (4.6, y - RADIUS), colour=FORCE)
    d.save("diagram_angle_loop")


def cascade():
    d = Diagram(14.6, 5.0)
    y = 3.05
    # Outer loop: position error to wanted lean.
    d.text(0.72, y + 0.22, r"wanted $x = 0$", CART)
    d.wire((0.2, y), (1.5, y), colour=CART)
    d.add(1.7, y, left="+", below="-")
    d.wire((1.9, y), (2.35, y), (2.35, y + 0.45), (2.7, y + 0.45), colour=CART)
    d.tap(2.35, y, CART)
    d.wire((2.35, y), (2.35, y - 0.45), (2.7, y - 0.45), colour=CART)
    d.block(3.15, y + 0.45, r"$K_{p,x}$", height=0.62)
    d.block(3.15, y - 0.45, r"$\dfrac{K_{i,x}}{s}$", height=0.72)
    d.wire((3.6, y + 0.45), (4.4, y + 0.45), (4.4, y + RADIUS), colour=POLE)
    d.wire((3.6, y - 0.45), (3.95, y - 0.45), (3.95, y), (4.2, y), colour=POLE)
    d.add(4.4, y, left="+", above="+", below="-")
    d.wire((4.6, y), (5.0, y), colour=POLE)
    d.limit(5.4, y, "±10°")
    d.wire((5.8, y), (7.0, y), colour=POLE)
    d.text(6.36, y + 0.4, "wanted\nlean", POLE, 10)
    # Inner loop: lean error to force.
    d.add(7.2, y, left="-", below="+")
    d.wire((7.4, y), (7.8, y), colour=POLE)
    d.block(8.2, y, r"$K_{p,\theta}$", 0.8)
    d.wire((8.6, y), (9.0, y), colour=FORCE)
    d.add(9.2, y, left="+", below="+")
    d.wire((9.4, y), (9.7, y), colour=FORCE)
    d.limit(10.1, y, "±10 N")
    d.wire((10.5, y), (11.3, y), colour=FORCE)
    d.text(10.98, y + 0.22, r"$F$", FORCE)
    d.add(11.5, y, left="+", above="+")
    d.wire((11.5, 4.45), (11.5, y + RADIUS), colour=MUTED)
    d.text(11.5, 4.62, "side push", MUTED, 10)
    d.wire((11.7, y), (12.1, y), colour=FORCE)
    d.block(12.9, y, "Cart and pole", 1.6, 1.0)
    # Measurements and feedback.
    d.wire((13.7, y + 0.25), (14.45, y + 0.25), colour=CART)
    d.text(14.3, y + 0.47, r"$x$", CART)
    d.wire((13.7, y - 0.2), (14.45, y - 0.2), colour=POLE)
    d.text(14.34, y - 0.42, r"$\theta$", POLE)
    d.tap(13.88, y - 0.2, POLE)
    d.wire((13.88, y - 0.2), (13.88, 1.3), (7.2, 1.3), (7.2, y - RADIUS), colour=POLE)
    d.tap(9.2, 1.3, POLE)
    d.wire((9.2, 1.3), (9.2, 1.6), colour=POLE)
    d.block(9.2, 1.9, r"$K_{d,\theta}\,s$", 1.0)
    d.wire((9.2, 2.2), (9.2, y - RADIUS), colour=FORCE)
    d.tap(14.1, y + 0.25, CART)
    d.wire((14.1, y + 0.25), (14.1, 0.4), (1.7, 0.4), (1.7, y - RADIUS), colour=CART)
    d.tap(4.4, 0.4, CART)
    d.wire((4.4, 0.4), (4.4, 1.2), colour=CART)
    d.block(4.4, 1.5, r"$K_{d,x}\,s$", 1.0)
    d.wire((4.4, 1.8), (4.4, y - RADIUS), colour=POLE)
    d.group(1.3, 0.75, 5.95, 4.3, "Position loop: outer, slow")
    d.group(6.85, 0.95, 10.65, 4.3, "Angle loop: inner, fast")
    d.save("diagram_cascade")


if __name__ == "__main__":
    import sys

    PREVIEW = "--preview" in sys.argv  # also write PNG copies, to look at while editing
    plt.rcParams["svg.hashsalt"] = "block-diagrams"  # the same drawing gives the same file
    open_loop()
    textbook_pid()
    angle_loop()
    cascade()
