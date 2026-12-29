"""Draws the block diagrams in the double pendulum notes. Writes SVG files to results/."""

import sys

import double_pendulum as dp
from diagram import CART, FORCE, INK, MUTED, POLE, Diagram

UPPER = "#8a4fc4"
ENDING = "png" if "--png" in sys.argv else "svg"  # a picture to look at while editing


def save(d, name):
    d.save(dp.RESULTS / f"diagram_{name}.{ENDING}")


def plant(d, x, y, middle=r"$\theta_1$"):
    """The system, with its three measured outputs. Returns the right-hand ends."""
    d.block(x, y, "Cart and\ntwo rods", 1.7, 1.5)
    ends = []
    for dy, label, colour in ((0.5, r"$\theta_2$", UPPER), (0, middle, POLE), (-0.5, r"$x$", CART)):
        d.wire((x + 0.85, y + dy), (x + 2.3, y + dy), colour=colour)
        d.text(x + 2.25, y + dy + 0.2, label, colour, ha="right")
        ends.append((x + 1.5, y + dy))
    return ends


def pid():
    d = Diagram(9.4, 4.0)
    y = 2.3
    upper, _, cart = plant(d, 6.6, y, r"$\theta_1$, not used")
    d.block(2.0, y, "PID", 1.2, 0.7)
    d.block(2.0, 0.9, "PD", 1.2, 0.7)
    d.tap(*upper, UPPER)
    d.wire(upper, (upper[0], 3.7), (0.6, 3.7), (0.6, y), (1.4, y), colour=UPPER)
    d.text(1.0, y + 0.2, r"$\theta_2$", UPPER)
    d.tap(*cart, CART)
    d.wire(cart, (cart[0], 0.25), (0.6, 0.25), (0.6, 0.9), (1.4, 0.9), colour=CART)
    d.text(1.0, 1.1, r"$x$", CART)
    d.wire((2.6, y), (3.5, y), colour=FORCE)
    d.wire((2.6, 0.9), (3.7, 0.9), (3.7, y - 0.2), colour=FORCE)
    d.add(3.7, y, left="+", below="+")
    d.wire((3.9, y), (4.4, y), colour=FORCE)
    d.limit(4.8, y, "±20 N")
    d.wire((5.2, y), (5.75, y), colour=FORCE)
    d.text(5.47, y + 0.22, r"$F$", FORCE)
    save(d, "pid")


def swing_up():
    d = Diagram(10.6, 4.2)
    y = 2.4
    d.group(0.2, 0.75, 6.2, 4.0, "Four stages, one at a time")
    rows = (
        (3.35, "Spring and damper", "spinning"),
        (2.7, "LQR about hanging", "nearly at rest"),
        (2.05, r"Plan $F(t)$ with $K(t)$", "hanging still at the start"),
        (1.4, "LQR about upright", "the plan has ended"),
    )
    for row, name, when in rows:
        d.block(1.6, row, name, 2.2, 0.5, size=10)
        d.text(2.85, row + 0.02, when, MUTED, 9.5, ha="left")
        d.wire((4.75, row), (5.3, row), colour=FORCE, arrow=False)
    d.wire((5.3, 3.35), (5.3, 1.4), colour=FORCE, arrow=False)
    d.tap(5.3, y, FORCE)
    d.wire((5.3, y), (7.0, y), colour=FORCE)
    d.text(6.55, y + 0.22, r"force $F$", FORCE)
    d.block(7.85, y, "Cart and\ntwo rods", 1.7, 1.0)
    d.wire((8.7, y), (9.6, y), (9.6, 0.65), arrow=False)
    d.text(9.2, y + 0.22, "sensors")
    d.wire((9.6, 0.65), (9.6, 0.35), (8.75, 0.35))
    d.block(7.85, 0.35, "Kalman filter", 1.8, 0.5, size=11)
    d.wire((6.95, 0.35), (0.7, 0.35), (0.7, 0.75), colour=INK)
    d.text(4.0, 0.53, "estimated state: chooses the stage and is what each stage acts on", MUTED, 9.5)
    save(d, "swing_up")


if __name__ == "__main__":
    pid()
    swing_up()
