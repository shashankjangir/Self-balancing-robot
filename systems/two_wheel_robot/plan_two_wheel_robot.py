"""Works out the move of 1 m and saves it: python plan_two_wheel_robot.py"""

import numpy as np

from two_wheel_robot import PLAN, TwoWheelRobot, planning

DISTANCE = 1.0  # m
DURATION = 5.0  # s
VOLTS = 6.0  # of 7.4, so that some is left for corrections


def solve():
    plant = TwoWheelRobot()
    start, end = np.zeros(6), np.array([DISTANCE, 0, 0, 0, 0, 0])
    return plant, planning.optimise(plant, start, end, DURATION, 100, [VOLTS, 1.0])


if __name__ == "__main__":
    plant, motion = solve()
    PLAN.parent.mkdir(exist_ok=True)
    planning.save(PLAN, plant, *motion)
    _, states, inputs = motion
    print(f"Top speed {states[3].max():.3f} m/s, largest lean {np.degrees(np.abs(states[1]).max()):.1f} deg, "
          f"most volts {np.abs(inputs[0]).max():.2f}")  # fmt: skip
