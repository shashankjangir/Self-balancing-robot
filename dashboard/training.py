"""Trains policies in a separate process, so that the simulation stays smooth meanwhile."""

import multiprocessing
import os
import sys
import time
from pathlib import Path

import numpy as np
import navigation

sys.path.append(str(Path(__file__).parents[1] / "systems"))
import train  # noqa: E402

IDLE = {
    "type": "training", "state": "idle", "system": None, "task": None, "elapsed": 0, "minutes": 0,
    "mode": "fast", "steps": 0, "scores": [], "survived": 0, "message": "",
}  # fmt: skip


MODES = ("live", "fast", "preview")


class Attempts:
    """Track one copy continuously, even when its frames are hidden."""

    def __init__(self, period):
        self.period = period
        self.episode, self.failures, self.age, self.best = 1, 0, 0, 0
        self.ended = False

    def advance(self, failed, late):
        if self.ended:
            self.episode += 1
            self.age = 0
        self.age += 1
        self.ended = failed or late
        self.failures += int(failed)
        if self.ended:
            self.best = max(self.best, self.age)

    def sample(self, state, inputs, failed, late):
        return {
            "pose": state, "inputs": inputs, "sent": time.perf_counter(),
            "episode": self.episode, "failures": self.failures,
            "seconds": round(self.age * self.period, 4),
            "best": round(self.best * self.period, 4), "failed": failed, "timeout": late,
        }


def job(system, task, minutes, path, pipe, stop, requested):
    """Change pacing and output at decision boundaries, keeping the same trainer."""
    try:
        plant = train.make_plant(system)
        period = navigation.PERIOD if task == "navigate" else plant.period * train.learning.HOLD
        attempts = Attempts(period)
        mode = None
        due = None
        next_preview = 0

        def observe(state, inputs, failed, late):
            nonlocal due, mode, next_preview
            attempts.advance(failed, late)
            target = MODES[requested.value]
            if mode != target:
                mode = target
                due = None
                next_preview = 0
                # Send the acknowledgement in order with the frames it applies to.
                pipe.send({"mode": mode})
            if task == "navigate" and mode == "preview" and time.perf_counter() >= next_preview:
                pipe.send({"steering": inputs})
                next_preview = time.perf_counter() + 3
            if mode != "live":
                return True
            now = time.perf_counter()
            if task == "navigate":
                sample = attempts.sample(None, None, failed, late)
                sample["frame"] = state.frame()
            else:
                sample = attempts.sample(state, inputs, failed, late)
            pipe.send({"sample": sample})
            if due is None or now - due > period:
                due = now
            due += period
            return not stop.wait(max(0, due - time.perf_counter()))

        def preview(weights, mean, var):
            nonlocal next_preview
            if mode == "preview" and time.perf_counter() >= next_preview:
                pipe.send({"policy": (weights, mean, var)})
                next_preview = time.perf_counter() + 3

        if task == "navigate":
            navigation.optimise(system, path, minutes, pipe.send, stop.is_set, observe)
        else:
            train.learning.train(
                plant, task, path, minutes, pipe.send, stop.is_set, observe=observe, preview=preview,
            )
        pipe.send({"state": "stopped" if stop.is_set() else "done"})
    except Exception as error:  # show it on the page: nobody is watching this process
        pipe.send({"state": "error", "message": f"Training stopped: {error}"})


class Training:
    """The one training run that this server allows at a time, shared by all browser tabs."""

    def __init__(self):
        self.progress = dict(IDLE)
        self.version = 0  # goes up with every change
        self._process = None
        self.sample = None
        self._policy = None

    @property
    def running(self) -> bool:
        return self.progress["state"] == "running"

    def start(self, system: str, task: str, minutes: float, mode="fast") -> None:
        if mode not in MODES:
            raise ValueError("Unknown training mode.")
        self.poll()
        if self.running:
            raise ValueError("A training run is already going. Stop it first.")
        # One thread for the maths: the networks are small, and the page needs the other cores.
        os.environ["OPENBLAS_NUM_THREADS"] = "1"
        self.sample = self._policy = None
        self._practice = None
        self._requested = multiprocessing.Value("i", MODES.index(mode))
        self._pipe, far_end = multiprocessing.Pipe(duplex=False)
        self._stop = multiprocessing.Event()
        path = train.policy_path(system, task)
        self._process = multiprocessing.Process(
            target=job, args=(system, task, minutes, path, far_end, self._stop, self._requested), daemon=True
        )
        self._process.start()
        far_end.close()
        self._change({**IDLE, "state": "running", "system": system, "task": task, "minutes": minutes, "mode": mode})

    def switch(self, system, mode):
        if not self.running or system != self.progress["system"]:
            raise ValueError("No training run on this system.")
        if mode not in MODES:
            raise ValueError("Unknown training mode.")
        self._requested.value = MODES.index(mode)

    def stop(self) -> None:
        if self.running:
            self._stop.set()

    def poll(self) -> None:
        """Take in what the training process has said since last time."""
        if not self.running:
            return
        try:
            while self._pipe.poll():
                news = self._pipe.recv()
                if "sample" in news:
                    self.sample = news["sample"]
                elif "steering" in news:
                    if self._practice is None:
                        self._practice = navigation.Trial(self.progress["system"])
                        self._period = navigation.PERIOD
                        self._preview = Attempts(self._period)
                    self._policy = news["steering"]
                elif "policy" in news:
                    if self._practice is None:
                        plant = train.make_plant(self.progress["system"])
                        self._period = plant.period * train.learning.HOLD
                        self._preview = Attempts(self._period)
                        self._practice = train.learning.Practice(
                            plant, self.progress["task"], 1, np.random.default_rng(123)
                        )
                        self._practice.age[:] = 0
                    self._policy = train.learning.Policy(self._practice.plant, *news["policy"])
                else:
                    if "mode" in news:
                        self.sample = self._policy = None
                        self._next = 0
                    self._change(news)
        except (EOFError, BrokenPipeError):
            if self.running:
                self._change({"state": "error", "message": "The training process ended by itself."})

        now = time.perf_counter()
        if self.running and self._policy is not None and now >= self._next:
            if self.progress["task"] == "navigate":
                failed, success = self._practice.step(self._policy)
                self._preview.advance(failed, success)
                self.sample = self._preview.sample(None, None, failed, success)
                self.sample["frame"] = self._practice.session.frame()
                self._next = now + self._period
                return
            action = self._policy(self._practice.state)
            _, failed, late, ended = self._practice.step(action)
            inputs = action[0] * self._practice.plant.limits
            self._preview.advance(bool(failed[0]), bool(late[0]))
            self.sample = self._preview.sample(ended[:, 0], inputs, bool(failed[0]), bool(late[0]))
            self._next = max(now, self._next + self._period) if self._next else now + self._period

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
