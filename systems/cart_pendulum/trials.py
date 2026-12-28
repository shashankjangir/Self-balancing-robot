"""The tests that every cart pendulum controller takes. Targets are in plans/project-plan.md.

A controller needs reset(), and force(x, theta), which returns the push in newtons.
"""

import mujoco
import numpy as np

import cart_pendulum as cp


def simulate(controller, lean_degrees, duration, side_push=0.0):
    """Start still at the centre with a lean. Returns times, states and forces per 1 ms step.

    `side_push` is a steady force on the cart that the controller is not told about.
    """
    model = cp.load_model()
    data = mujoco.MjData(model)
    data.qpos[1] = np.radians(lean_degrees)
    data.qfrc_applied[0] = side_push
    steps_per_control = round(cp.PERIOD / model.opt.timestep)
    controller.reset()
    times, states, forces = [], [], []
    for step in range(round(duration / model.opt.timestep) + 1):
        if step % steps_per_control == 0:
            data.ctrl[0] = controller.force(*data.qpos)
        times.append(data.time)
        states.append(np.concatenate([data.qpos, data.qvel]))
        forces.append(np.clip(data.ctrl[0], -cp.MAX_FORCE, cp.MAX_FORCE))
        mujoco.mj_step(model, data)
    return np.array(times), np.array(states), np.array(forces)


def recovery_time(controller, lean_degrees=10.0, duration=10.0):
    """Seconds until the pole is within 1 degree of upright for good, or infinity."""
    times, states, _ = simulate(controller, lean_degrees, duration)
    outside = np.flatnonzero(np.abs(states[:, 1]) > np.radians(1))
    if not len(outside):
        return 0.0
    return np.inf if outside[-1] == len(times) - 1 else float(times[outside[-1] + 1])


def furthest_cart(controller, lean_degrees=1.0, duration=30.0):
    """The furthest the cart gets from the centre, in metres."""
    _, states, _ = simulate(controller, lean_degrees, duration)
    return float(np.abs(states[:, 0]).max())


def largest_recoverable_lean(controller):
    """The largest whole-degree starting lean from which the pole is upright within 10 s."""
    lean = 0
    while lean < 90 and np.isfinite(recovery_time(controller, lean + 1)):
        lean += 1
    return lean


def target_rows(controller):
    """(target, required, measured, passed) for each target this controller can attempt."""
    recovery = recovery_time(controller)
    cart = furthest_cart(controller)
    return [
        ("Recover from a 10° lean", "within 3 s", f"{recovery:.2f} s", recovery <= 3),
        ("Hold the cart for 30 s", "within ±0.05 m", f"±{cart:.3f} m", cart <= 0.05),
    ]
