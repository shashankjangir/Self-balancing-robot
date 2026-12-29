"""Works out how to roll 1 m and stop, along x and along the diagonal. Saves results/*_plan.csv."""

import numpy as np

from ballbot import MOVES, RESULTS, Ballbot, planning

DISTANCE = 1.0  # m
DURATION = 2.5  # s
PIECES = 50
TORQUE = 2.0  # N m, which keeps a third of the motors for corrections
LEAN = np.radians(10)

if __name__ == "__main__":
    plant = Ballbot()
    for name, direction in zip(MOVES, (0, 45)):
        end = np.zeros(8)
        end[:2] = DISTANCE * np.cos(np.radians(direction)), DISTANCE * np.sin(np.radians(direction))
        times, states, inputs = planning.optimise(
            plant, np.zeros(8), end, DURATION, PIECES, [TORQUE, TORQUE], {2: LEAN, 3: LEAN},
            smooth=0.02,
        )  # fmt: skip
        planning.save(RESULTS / f"{name}_plan.csv", plant, times, states, inputs)
        print(f"{name}: most torque {np.abs(inputs).max():.2f} N m on one axis, "
              f"most lean {np.degrees(np.abs(states[2:4])).max():.1f} deg on one axis")  # fmt: skip
