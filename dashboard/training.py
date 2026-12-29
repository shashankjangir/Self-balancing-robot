"""Trains policies in a separate process, so that the simulation stays smooth meanwhile."""

import multiprocessing
import os
import sys
from pathlib import Path

import numpy as np

sys.path.append(str(Path(__file__).parents[1] / "systems"))
import train  # noqa: E402

IDLE = {
    "type": "training", "state": "idle", "system": None, "task": None, "elapsed": 0, "minutes": 0,
    "steps": 0, "scores": [], "survived": 0, "message": "",
}  # fmt: skip


def job(system, task, minutes, path, pipe, stop):
    """Runs in the training process."""
    try:
        train.learning.train(train.make_plant(system), task, path, minutes, pipe.send, stop.is_set)
        pipe.send({"state": "stopped" if stop.is_set() else "done"})
    except Exception as error:  # show it on the page: nobody is watching this process
        pipe.send({"state": "error", "message": f"Training stopped: {error}"})


class Training:
    """The one training run that this server allows at a time, shared by all browser tabs."""

    def __init__(self):
        self.progress = dict(IDLE)
        self.version = 0  # goes up with every change
        self._process = None

    @property
    def running(self) -> bool:
        return self.progress["state"] == "running"

    def start(self, system: str, task: str, minutes: float) -> None:
        self.poll()
        if self.running:
            raise ValueError("A training run is already going. Stop it first.")
        # One thread for the maths: the networks are small, and the page needs the other cores.
        os.environ["OPENBLAS_NUM_THREADS"] = "1"
        self._pipe, far_end = multiprocessing.Pipe(duplex=False)
        self._stop = multiprocessing.Event()
        path = train.policy_path(system, task)
        self._process = multiprocessing.Process(
            target=job, args=(system, task, minutes, path, far_end, self._stop), daemon=True
        )
        self._process.start()
        far_end.close()
        self._change({**IDLE, "state": "running", "system": system, "task": task, "minutes": minutes})

    def stop(self) -> None:
        if self.running:
            self._stop.set()

    def poll(self) -> None:
        """Take in what the training process has said since last time."""
        if not self.running:
            return
        try:
            while self._pipe.poll():
                self._change(self._pipe.recv())
        except (EOFError, BrokenPipeError):
            if self.running:
                self._change({"state": "error", "message": "The training process ended by itself."})

    def _change(self, news: dict) -> None:
        self.progress = {**self.progress, **news}
        self.version += 1

    def close(self) -> None:
        if self._process and self._process.is_alive():
            self._process.terminate()


def saved(path) -> dict | None:
    """What is known about a saved policy, or None if there is none."""
    try:
        with np.load(path) as policy:
            return {key: float(policy[key]) for key in ("survived", "reward", "steps")}
    except (OSError, KeyError, ValueError):
        return None
