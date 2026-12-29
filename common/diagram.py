"""Draws control block diagrams for the lesson notes."""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyBboxPatch, Rectangle

INK, MUTED, FILL = "#191919", "#5c5c5c", "#f3f6f9"
POLE, CART, FORCE = "#d9541e", "#1f6fd0", "#00806a"  # signals, as in the plots and dashboard
RADIUS = 0.2  # of a summing junction
plt.rcParams["svg.hashsalt"] = "block-diagrams"  # the same drawing gives the same file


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

    def save(self, path):
        """Writes an SVG. A path ending in .png gives a picture to look at while editing."""
        self.fig.savefig(path, metadata={"Date": None} if str(path).endswith("svg") else None)
        plt.close(self.fig)
