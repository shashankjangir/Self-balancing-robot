"""Draws the block diagrams in the ball and plate notes. Writes SVG files to results/."""

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).parents[2] / "common"))
from diagram import CART, FORCE, INK, MUTED, POLE, RADIUS, Diagram  # noqa: E402

RESULTS = Path(__file__).with_name("results")


def chain():
    """One axis: a command goes through the servo, then gravity, then two running totals."""
    d = Diagram(10.6, 1.7)
    y = 0.95
    d.text(0.85, y + 0.24, r"command $u_x$", FORCE)
    d.wire((0.2, y), (1.7, y), colour=FORCE)
    d.block(2.4, y, "Servo\n(lag 0.05 s)", 1.4, 0.8, 11)
    d.wire((3.1, y), (4.1, y), colour=POLE)
    d.text(3.6, y + 0.24, r"tilt $\alpha$", POLE)
    d.block(4.8, y, r"$\frac{5}{7}\,g\,\sin\alpha$", 1.4, 0.8)
    d.wire((5.5, y), (6.5, y), colour=INK)
    d.text(6.0, y + 0.24, r"$\ddot x$")
    d.block(6.9, y, r"$\dfrac{1}{s}$", 0.8, 0.8)
    d.wire((7.3, y), (8.3, y), colour=CART)
    d.text(7.8, y + 0.24, r"speed $\dot x$", CART)
    d.block(8.7, y, r"$\dfrac{1}{s}$", 0.8, 0.8)
    d.wire((9.1, y), (10.4, y), colour=CART)
    d.text(9.75, y + 0.24, r"position $x$", CART)
    d.save(RESULTS / "diagram_chain.svg")


def two_loops():
    d = Diagram(9.6, 4.4)
    for y, axis, way, side in ((3.05, "x", 1, "above"), (1.35, "y", -1, "below")):
        d.text(0.75, y + 0.24, f"wanted ${axis}$", CART)
        d.wire((0.2, y), (1.5, y), colour=CART)
        d.add(1.7, y, left="+", **{side: "-"})
        d.wire((1.9, y), (2.7, y), colour=CART)
        d.text(2.3, y + 0.24, "error", CART, 10)
        d.block(3.2, y, "PID", 1.0, 0.7)
        d.wire((3.7, y), (4.4, y), colour=FORCE)
        d.limit(4.8, y, "±12°")
        d.wire((5.2, y), (6.4, y), colour=FORCE)
        d.text(5.8, y + 0.24, f"$u_{axis}$", FORCE)
        d.wire((8.2, y), (9.4, y), colour=CART)
        d.text(8.95, y + 0.24, f"${axis}$", CART)
        d.tap(8.6, y, CART)
        back = y + 1.0 * way
        d.wire((8.6, y), (8.6, back), (1.7, back), (1.7, y + RADIUS * way), colour=CART)
    d.block(7.3, 2.2, "Servos,\nplate\nand ball", 1.8, 2.5)
    d.save(RESULTS / "diagram_two_loops.svg")


def tracking():
    d = Diagram(9.4, 2.9)
    y = 1.95
    d.block(1.0, y, "Circle", 1.3, 0.8)
    d.text(1.0, y + 0.6, "goal at time t", MUTED, 10)
    d.wire((1.65, y), (3.3, y), colour=CART)
    d.text(2.45, y + 0.42, "wanted place\nand speed", CART, 10)
    d.add(3.5, y, left="+", below="-")
    d.wire((3.7, y), (4.5, y))
    d.block(4.95, y, r"$K$")
    d.wire((5.4, y), (6.6, y), colour=FORCE)
    d.text(6.0, y + 0.24, "two tilts", FORCE, 10)
    d.block(7.5, y, "Servos,\nplate, ball", 1.8, 1.0)
    d.wire((8.4, y), (8.9, y), (8.9, 0.6), (3.5, 0.6), (3.5, y - RADIUS))
    d.text(6.2, 0.36, "place, tilt and speed on both axes: 6 numbers", MUTED, 10)
    d.save(RESULTS / "diagram_tracking.svg")


if __name__ == "__main__":
    chain()
    two_loops()
    tracking()
