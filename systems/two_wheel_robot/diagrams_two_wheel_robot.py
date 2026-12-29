"""Draws the block diagrams in the two-wheel robot's notes. Writes SVG files to results/."""

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).parents[2] / "common"))
from diagram import CART, FORCE, INK, MUTED, POLE, RADIUS, Diagram  # noqa: E402

RESULTS = Path(__file__).with_name("results")


def motor(ending="svg"):
    d = Diagram(10.6, 2.9)
    y = 1.9
    d.text(0.7, y + 0.22, "volts", FORCE)
    d.wire((0.2, y), (1.4, y), colour=FORCE)
    d.limit(1.8, y, "battery")
    d.wire((2.2, y), (2.8, y), colour=FORCE)
    d.block(3.2, y, r"$k$", 0.8)
    d.wire((3.6, y), (4.3, y), colour=FORCE)
    d.add(4.5, y, left="+", below="-")
    d.wire((4.7, y), (6.3, y), colour=FORCE)
    d.text(5.5, y + 0.22, r"torque $\tau$", FORCE)
    d.block(7.3, y, "Wheels and body", 2.0, 1.0)
    d.wire((8.3, y + 0.25), (10.3, y + 0.25), colour=POLE)
    d.text(9.6, y + 0.47, r"pitch $\theta$", POLE)
    d.wire((8.3, y - 0.2), (10.3, y - 0.2), colour=CART)
    d.text(9.75, y - 0.42, r"speed $v$", CART)
    d.tap(9.0, y + 0.25, POLE)
    d.wire((9.0, y + 0.25), (9.0, 0.75), (7.5, 0.75), colour=POLE)
    d.tap(8.7, y - 0.2, CART)
    d.wire((8.7, y - 0.2), (8.7, 0.45), (7.5, 0.45), colour=CART)
    d.block(6.5, 0.6, "Wheel speed seen\nfrom the body", 2.0, 0.8, size=10)
    d.wire((5.5, 0.6), (4.95, 0.6))
    d.block(4.5, 0.6, r"$e$", 0.9)
    d.wire((4.5, 0.9), (4.5, y - RADIUS), colour=FORCE)
    d.text(3.2, 0.6, "back EMF", MUTED, 10)
    d.save(RESULTS / f"diagram_motor.{ending}")


def pid(ending="svg"):
    d = Diagram(14.4, 4.6)
    y = 2.9
    d.text(0.62, y + 0.4, "wanted\ndistance", CART, 10)
    d.wire((0.2, y), (1.2, y), colour=CART)
    d.add(1.4, y, left="+", below="-")
    d.wire((1.6, y), (2.0, y), colour=CART)
    d.block(2.45, y, r"$P$")
    d.wire((2.9, y), (3.9, y), colour=CART)
    d.text(3.4, y + 0.4, "wanted\nspeed", CART, 10)
    d.add(4.1, y, left="+", below="-")
    d.wire((4.3, y), (4.7, y), colour=CART)
    d.block(5.25, y, r"$P + I$", 1.1)
    d.wire((5.8, y), (6.8, y), colour=POLE)
    d.text(6.3, y + 0.4, "wanted\nlean", POLE, 10)
    d.add(7.0, y, left="-", below="+")
    d.wire((7.2, y), (7.6, y), colour=POLE)
    d.block(8.15, y, r"$P + D$", 1.1)
    d.wire((8.7, y), (9.7, y), colour=FORCE)
    d.text(9.2, y + 0.4, "forward\nvolts", FORCE, 10)
    d.block(10.4, y, "Mix with turn\nBalance first", 1.4, 0.9, size=10)
    d.wire((11.1, y), (11.7, y), colour=FORCE)
    d.block(12.35, y, "Robot", 1.3, 1.0)
    d.wire((10.4, 4.0), (10.4, y + 0.45), colour=MUTED)
    d.text(10.4, 4.17, "turn volts from the yaw loop", MUTED, 10)
    d.wire((13.0, y), (13.9, y), (13.9, 0.75), (13.2, 0.75))
    d.text(13.45, y + 0.22, "sensors", size=10)
    d.block(12.35, 0.75, "Filter", 1.7, 0.8)
    d.wire((11.5, 1.0), (7.0, 1.0), (7.0, y - RADIUS), colour=POLE)
    d.text(9.3, 1.2, "lean", POLE, 10)
    d.wire((11.5, 0.75), (4.1, 0.75), (4.1, y - RADIUS), colour=CART)
    d.text(5.3, 0.93, "speed", CART, 10)
    d.wire((11.5, 0.5), (1.4, 0.5), (1.4, y - RADIUS), colour=CART)
    d.text(2.6, 0.68, "distance", CART, 10)
    for x0, x1, title in ((1.05, 3.05, "10 times a second"), (3.75, 5.95, "50 times a second"),
                          (6.6, 8.85, "250 times a second")):  # fmt: skip
        d.group(x0, 1.45, x1, 3.95, title)
    d.save(RESULTS / f"diagram_pid.{ending}")


def complementary(ending="svg"):
    d = Diagram(11.4, 3.4)
    y = 2.4
    d.text(0.85, y + 0.22, "gyro", POLE)
    d.wire((0.2, y), (1.5, y), colour=POLE)
    d.block(2.1, y, "× 4 ms", 1.2)
    d.wire((2.7, y), (3.9, y), colour=POLE)
    d.text(3.3, y + 0.22, "turned by", size=10)
    d.add(4.1, y, left="+", below="+")
    d.wire((4.3, y), (7.7, y), colour=POLE)
    d.text(5.3, y + 0.22, "lean by gyro", size=10)
    d.add(7.9, y, left="+", below="+")
    d.wire((8.1, y), (11.2, y), colour=POLE)
    d.text(10.4, y + 0.22, "estimated lean", POLE)
    d.tap(6.4, y, POLE)
    d.wire((6.4, y), (6.4, 1.5), colour=POLE)
    d.add(6.4, 1.3, left="+")
    d.text(6.55, 1.68, "−", size=12)
    d.wire((0.2, 1.3), (6.2, 1.3), colour=POLE)
    d.text(1.5, 1.52, "accelerometer's lean", POLE)
    d.wire((6.6, 1.3), (7.3, 1.3))
    d.block(7.9, 1.3, "× 0.004", 1.2)
    d.wire((7.9, 1.6), (7.9, y - RADIUS))
    d.text(8.1, 1.88, "small correction", size=10, ha="left")
    d.tap(9.8, y, POLE)
    d.wire((9.8, y), (9.8, 0.45), (6.0, 0.45), colour=POLE)
    d.block(5.2, 0.45, "One step later", 1.6)
    d.wire((4.4, 0.45), (4.1, 0.45), (4.1, y - RADIUS), colour=POLE)
    d.save(RESULTS / f"diagram_complementary.{ending}")


def states(ending="svg"):
    d = Diagram(9.6, 2.7)
    y = 1.5
    for x, name in ((1.4, "DISARMED\nmotors off"), (4.8, "ARMED\nbalancing"), (8.2, "FAULT\nmotors off")):
        d.block(x, y, name, 1.7, 0.9, size=11)
    d.wire((2.25, y + 0.15), (3.95, y + 0.15), colour=FORCE)
    d.text(3.1, y + 0.55, "arm: fresh IMU,\nupright for 1 s", FORCE, 9.5)
    d.wire((3.95, y - 0.2), (2.25, y - 0.2))
    d.text(3.1, y - 0.42, "disarm", INK, 9.5)
    d.wire((5.65, y), (7.35, y), colour=POLE)
    d.text(6.5, y + 0.55, "past 30°, IMU 12 ms\nold, or not a number", POLE, 9.5)
    d.wire((8.2, y - 0.45), (8.2, 0.4), (1.4, 0.4), (1.4, y - 0.45))
    d.text(4.8, 0.6, "a person clears the fault", INK, 9.5)
    d.save(RESULTS / f"diagram_states.{ending}")


if __name__ == "__main__":
    for draw in (motor, pid, complementary, states):
        draw(*sys.argv[1:])
