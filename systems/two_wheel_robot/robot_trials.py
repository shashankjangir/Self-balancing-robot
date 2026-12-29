"""The tests that every robot controller takes. Targets are in plans/project-plan.md."""

import sys
from pathlib import Path

import numpy as np

sys.path.append(str(Path(__file__).parents[2] / "common"))
from control import Controller, KalmanFilter  # noqa: E402
from plant import simulate  # noqa: E402
from two_wheel_robot import Params, TwoWheelRobot  # noqa: E402

ROBOT = TwoWheelRobot()  # what the controllers believe
PERFECT = TwoWheelRobot(Params(motion_error=0))  # an accelerometer that feels only gravity
# Real sensors. The biases are assumptions: what may be left after calibrating at power-up.
REAL = {"noise": 1.0, "world": TwoWheelRobot(Params(accel_bias=1.0, gyro_bias=0.5))}
TILT, HOLD, PITCH_ERROR = 30, 0.10, 2  # degrees, metres, degrees


def leaning(degrees):
    return [0, np.radians(degrees), 0, 0, 0, 0]


def stood(states):
    return bool(np.abs(states[:, 1]).max() < np.radians(TILT))


def stand(controller, seconds=30, **conditions):
    """Balance from a 5 degree lean. The most it leaned (degrees) and rolled (m), and the average
    error of its pitch estimate over the last 10 s (degrees)."""
    seen = []
    act = controller.act

    def watched(measured, goal=None):
        inputs = act(measured, goal)
        seen.append(controller.state[1])
        return inputs

    controller.act = watched
    try:
        _, states, _ = simulate(ROBOT, controller, leaning(5), seconds, **conditions)
    finally:
        del controller.act
    error = np.array(seen[-2500:]) - states[::4, 1][-2500:]
    return (
        float(np.degrees(np.abs(states[:, 1]).max())),
        float(np.abs(states[:, 0]).max()),
        float(np.degrees(np.abs(error.mean()))),
    )


def push(newton_seconds, start=0.3, lasts=0.1):
    """A short push forwards on the body's centre of mass."""

    def disturb(time, model, data):
        on = start <= time < start + lasts
        body = model.body("body").id
        data.xfrc_applied[body, 0] = newton_seconds / lasts if on else 0

    return disturb


def largest(passes, step, most):
    """The largest multiple of step that passes, counting up until the first failure."""
    count = 0
    while count * step < most and passes((count + 1) * step):
        count += 1
    return count * step


def largest_lean(controller, plant=ROBOT, **conditions):
    def passes(lean):
        _, states, _ = simulate(plant, controller, leaning(lean), 2.5, **conditions)
        return np.abs(states[-1000:, 1]).max() < np.radians(5)

    return largest(passes, 1, 60)


def largest_push(controller, plant=ROBOT, **conditions):
    def passes(size):
        _, states, _ = simulate(plant, controller, leaning(0), 2.5, disturb=push(size), **conditions)
        return stood(states)

    return largest(passes, 0.02, 3)


def roll(controller, distance, duration=12, **conditions):
    """Ask for a new position. Returns the run, with distances measured from the goal."""
    goal = np.array([distance, 0, 0, 0, 0, 0])
    return simulate(ROBOT, controller, leaning(0), duration, goal=lambda _: goal, **conditions)


def arrival(times, states, distance):
    """Seconds until it is within 5 cm of the new position for good, or infinity."""
    outside = np.flatnonzero(np.abs(states[:, 0] - distance) > 0.05)
    if not stood(states) or outside[-1] == len(times) - 1:
        return np.inf
    return float(times[outside[-1] + 1])


def with_filter(law):
    return Controller(ROBOT, law, KalmanFilter(ROBOT))
