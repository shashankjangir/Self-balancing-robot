"""Trains a policy without the dashboard: python systems/train.py cart-pendulum balance --minutes 10

Saves the best policy so far to the system's results folder. Ctrl+C stops it and keeps that policy.
"""

import argparse
import importlib
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.append(str(HERE.parent / "common"))
import learning  # noqa: E402
from plant import Plant  # noqa: E402

# Where each system's Plant is: folder and module.
PLANTS = {
    "cart-pendulum": ("cart_pendulum", "cart_plant"),
    "two-wheel-robot": ("two_wheel_robot", "two_wheel_robot"),
    "ball-and-plate": ("ball_and_plate", "ball_and_plate"),
    "double-pendulum": ("double_pendulum", "double_pendulum"),
    "ballbot": ("ballbot", "ballbot"),
}


def make_plant(system):
    folder, name = PLANTS[system]
    if str(HERE / folder) not in sys.path:
        sys.path.append(str(HERE / folder))
    module = importlib.import_module(name)
    return next(
        kind for kind in vars(module).values()
        if isinstance(kind, type) and issubclass(kind, Plant) and kind.__module__ == name
    )()  # fmt: skip


def policy_path(system, task):
    return HERE / PLANTS[system][0] / "results" / f"policy_{task}.npz"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("system", choices=PLANTS)
    parser.add_argument("task")
    parser.add_argument("--minutes", type=float, default=10)
    args = parser.parse_args()
    plant = make_plant(args.system)
    if args.task not in plant.tasks:
        parser.error(f"tasks for {args.system}: {', '.join(plant.tasks)}")
    path = policy_path(args.system, args.task)

    def report(p):
        print(f"{p['elapsed']:6.0f} s  {p['steps'] / 1e6:6.2f} million steps  "
              f"average reward {p['scores'][-1]:.3f}  lasts 10 s: {p['survived']:.0%}", flush=True)  # fmt: skip

    try:
        learning.train(plant, args.task, path, args.minutes, report)
    except KeyboardInterrupt:
        pass
    print(f"The best policy is in {path}" if path.exists() else "Stopped before a policy was saved.")


if __name__ == "__main__":
    main()
