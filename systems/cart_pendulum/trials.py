"""The tests that every cart pendulum controller takes. Targets are in plans/project-plan.md.

A controller needs reset(), and force(x, theta), which returns the push in newtons.
"""

from dataclasses import dataclass

import mujoco
import numpy as np

import cart_pendulum as cp


@dataclass(frozen=True)
class Noise:
    """Random error added to every measurement (one standard deviation)."""

    position: float = 0.002  # m
    angle: float = 0.5  # degrees


EXACT = Noise(0, 0)


def simulate(
    controller, lean_degrees, duration, side_push=0.0, noise=EXACT, seed=0, params=None, cart=0.0
):
    """Start still with a lean, and the cart `cart` metres from the centre. Returns times, states and forces per 1 ms step.

    `side_push` is a steady force on the cart that the controller is not told about.
    The controller sees noisy measurements; the states returned are the true ones.
    `params` changes the simulated cart and pole, without telling the controller.
    """
    rng = np.random.default_rng(seed)
    spread = np.array([noise.position, np.radians(noise.angle)])
    model = cp.load_model()
    if params:
        cp.apply_params(model, params)
    data = mujoco.MjData(model)
    data.qpos[:] = cart, np.radians(lean_degrees)
    data.qfrc_applied[0] = side_push
    steps_per_control = round(cp.PERIOD / model.opt.timestep)
    controller.reset()
    times, states, forces = [], [], []
    for step in range(round(duration / model.opt.timestep) + 1):
        if step % steps_per_control == 0:
            data.ctrl[0] = controller.force(*(data.qpos + spread * rng.standard_normal(2)))
        times.append(data.time)
        states.append(np.concatenate([data.qpos, data.qvel]))
        forces.append(np.clip(data.ctrl[0], -cp.MAX_FORCE, cp.MAX_FORCE))
        mujoco.mj_step(model, data)
    return np.array(times), np.array(states), np.array(forces)


def recovery_time(controller, lean_degrees=10.0, duration=10.0, **conditions):
    """Seconds until the pole is within 1 degree of upright for good, or infinity."""
    times, states, _ = simulate(controller, lean_degrees, duration, **conditions)
    outside = np.flatnonzero(np.abs(cp.wrap(states[:, 1])) > np.radians(1))
    if not len(outside):
        return 0.0
    return np.inf if outside[-1] == len(times) - 1 else float(times[outside[-1] + 1])


def furthest_cart(controller, lean_degrees=1.0, duration=30.0, **conditions):
    """The furthest the cart gets from the centre, in metres."""
    _, states, _ = simulate(controller, lean_degrees, duration, **conditions)
    return float(np.abs(states[:, 0]).max())


def largest_recoverable_lean(controller):
    """The largest whole-degree starting lean from which the pole is upright within 10 s."""
    lean = 0
    while lean < 90 and np.isfinite(recovery_time(controller, lean + 1)):
        lean += 1
    return lean


def target_rows(controller, **conditions):
    """(target, required, measured, passed) for each target this controller can attempt."""
    recovery = recovery_time(controller, **conditions)
    cart = furthest_cart(controller, **conditions)
    return [
        ("Recover from a 10° lean", "within 3 s", f"{recovery:.2f} s", recovery <= 3),
        ("Hold the cart for 30 s", "within ±0.05 m", f"±{cart:.3f} m", cart <= 0.05),
    ]


def effort(forces, step=0.001):
    """Force squared, added up over time (N^2 s). Lower is gentler."""
    return float(np.sum(forces**2) * step)
