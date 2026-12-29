"""Control by a policy that was trained with systems/train.py or on the dashboard."""

from pathlib import Path

import numpy as np

import cart_plant
from control import Controller, KalmanFilter
from learning import Learned, Policy

RESULTS = Path(__file__).with_name("results")


class LearnedCart:
    """A trained policy, in the form that trials.py expects. filtered adds a Kalman filter."""

    def __init__(self, task, filtered=False):
        plant = cart_plant.CartPendulum()
        law = Learned(plant, Policy.load(plant, path(task)))
        self.controller = Controller(plant, law, KalmanFilter(plant) if filtered else None)

    def reset(self) -> None:
        self.controller.reset()

    def force(self, x: float, theta: float) -> float:
        return float(self.controller.act(np.array([x, theta]))[0])


def path(task):
    return RESULTS / f"policy_{task}.npz"


def trained(task) -> bool:
    return path(task).exists()
