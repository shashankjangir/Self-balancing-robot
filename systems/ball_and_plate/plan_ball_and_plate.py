"""Works out the fast move from one corner of the plate to the other. Saves results/move_plan.csv."""

import numpy as np

import ball_and_plate as bp
import planning

CORNER = 0.1  # m: from (-0.1, -0.1) to (0.1, 0.1)
DURATION = 1.1  # s; lesson 5 shows why it is not shorter
MOST_TILT = np.radians(9)  # leaves 3 of the 12 degrees for corrections
SMOOTH = 50.0  # the price of sudden changes in tilt, which make the ball hop
PIECES = 50


def plan(duration=DURATION, smooth=SMOOTH):
    ends = np.zeros((2, 6))
    ends[:, :2] = [[-CORNER, -CORNER], [CORNER, CORNER]]
    return planning.optimise(
        bp.BallAndPlate(), *ends, duration, PIECES, [MOST_TILT] * 2, {0: 0.13, 1: 0.13},
        smooth=smooth,
    )  # fmt: skip


if __name__ == "__main__":
    bp.PLAN.parent.mkdir(exist_ok=True)
    planning.save(bp.PLAN, bp.BallAndPlate(), *plan())
    print(f"Saved a move of {DURATION} s to {bp.PLAN.name}")
