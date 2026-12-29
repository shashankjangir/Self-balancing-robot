"""Draws the block diagrams in the ballbot notes. Writes SVG files to results/."""

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).parents[2] / "common"))
from diagram import CART, FORCE, INK, MUTED, POLE, RADIUS, Diagram  # noqa: E402

RESULTS = Path(__file__).with_name("results")


def pid():
    d = Diagram(12.2, 5.0)
    top, bottom = 3.9, 1.7
    for y, axis in ((top, "x"), (bottom, "y")):
        d.text(0.75, y + 0.24, f"wanted ${axis}$", CART)
        d.wire((0.2, y), (1.4, y), colour=CART)
        d.add(1.6, y, left="+", below="-")
        d.wire((1.8, y), (2.4, y), colour=CART)
        d.block(3.1, y, "Position\nPID", 1.4, 0.8, size=11)
        d.wire((3.8, y), (5.0, y), colour=POLE)
        d.text(4.4, y + 0.24, "wanted lean", POLE, 10)
        d.add(5.2, y, left="-", below="+")
        d.wire((5.4, y), (6.0, y), colour=POLE)
        d.block(6.6, y, "Lean\nPD", 1.2, 0.8, size=11)
        d.wire((7.2, y), (9.0, y), colour=FORCE)
        d.text(8.1, y + 0.24, f"torque $T_{axis}$", FORCE)
        d.wire((10.4, y), (11.9, y), colour=CART)
        d.text(11.55, y + 0.24, f"${axis}$", CART)
        d.wire((10.4, y - 0.3), (11.9, y - 0.3), colour=POLE)
        d.text(11.6, y - 0.52, f"$\\theta_{axis}$", POLE)
        d.block(9.7, y - 0.1, f"Ball and body,\n${axis}$ direction", 1.4, 1.0, size=10)
        low = y - 0.85
        d.tap(10.7, y - 0.3, POLE)
        d.wire((10.7, y - 0.3), (10.7, low), (5.2, low), (5.2, y - RADIUS), colour=POLE)
        d.tap(11.1, y, CART)
        d.wire((11.1, y), (11.1, low - 0.3), (1.6, low - 0.3), (1.6, y - RADIUS), colour=CART)
    d.save(RESULTS / "diagram_pid.svg")


def three_wheels():
    d = Diagram(13.0, 3.4)
    y = 2.1
    d.block(1.5, y, "Controller\n(thinks in x and y)", 2.2, 1.0, size=11)
    d.wire((2.6, y), (3.9, y), colour=FORCE)
    d.text(3.25, y + 0.24, r"$T_x,\ T_y$", FORCE)
    d.block(4.8, y, "Turn into the\nbody's own axes", 1.8, 1.0, size=11)
    d.wire((5.7, y), (6.4, y), colour=FORCE)
    d.block(7.3, y, "Split over\nthree wheels", 1.8, 1.0, size=11)
    for k, dy in enumerate((0.3, 0, -0.3)):
        d.wire((8.2, y + dy), (9.4, y + dy), colour=FORCE)
    d.text(8.8, y + 0.55, r"$\tau_1,\ \tau_2,\ \tau_3$", FORCE)
    d.block(10.3, y, "Wheels, ball\nand body", 1.8, 1.0, size=11)
    d.wire((11.2, y), (12.8, y))
    d.text(12.15, y + 0.24, "state", INK)
    d.tap(11.8, y)
    d.wire((11.8, y), (11.8, 0.7), (1.5, 0.7), (1.5, y - 0.5))
    d.tap(4.8, 0.7)
    d.wire((4.8, 0.7), (4.8, y - 0.5))
    d.text(5.4, 1.1, "which way\nit faces", MUTED, 10, ha="center")
    d.group(6.2, 1.3, 11.4, 3.2, "Idealised in this simulation")
    d.save(RESULTS / "diagram_three_wheels.svg")


if __name__ == "__main__":
    pid()
    three_wheels()
