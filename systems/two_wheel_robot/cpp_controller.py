"""Builds the robot's C++ controller and runs it in the simulation."""

import ctypes
import hashlib
import os
import shutil
import subprocess
import sys
from ctypes import POINTER, Structure, byref, c_float, c_int32, c_uint32, c_void_p
from pathlib import Path

import numpy as np

sys.path.append(str(Path(__file__).parents[2] / "common"))
from control import Controller, Law  # noqa: E402
from two_wheel_robot import RADIUS, TRACK  # noqa: E402

SOURCE = Path(__file__).parents[2] / "controller"
STATES = ("Disarmed", "Armed", "Fault")
FAULTS = ("", "leaned past 30°", "no fresh IMU data for 12 ms", "a number was not finite")


class Sensors(Structure):
    _fields_ = [("now_us", c_uint32), ("imu_us", c_uint32)] + [
        (name, c_float)
        for name in ("accel_forward", "accel_up", "pitch_rate", "left_wheel", "right_wheel")
    ]


class Output(Structure):
    _fields_ = [
        ("left_volts", c_float), ("right_volts", c_float), ("state", c_int32), ("fault", c_int32),
        *((name, c_float) for name in
          ("distance", "pitch", "yaw", "speed", "pitch_rate", "yaw_rate")),
    ]  # fmt: skip


def build() -> Path:
    """Compile the controller if its source changed. Returns the library."""
    files = sorted(SOURCE.glob("*.[ch]pp"))
    # A new name for each version, because Windows cannot replace a library that is in use.
    version = hashlib.sha256(b"".join(f.read_bytes() for f in files)).hexdigest()[:12]
    ending = ".dll" if os.name == "nt" else ".so"
    library = SOURCE / "build" / f"balance-{version}{ending}"
    if library.exists():
        return library
    compiler = shutil.which("g++")
    if not compiler:
        raise ValueError("The C++ controller needs the g++ compiler, which was not found.")
    library.parent.mkdir(exist_ok=True)
    part = library.with_name(f"part-{os.getpid()}{ending}")
    command = [compiler, "-std=c++17", "-O2", "-Wall", "-Wextra", "-fno-exceptions", "-fno-rtti",
               "-shared", "-o", part, *(f for f in files if f.suffix == ".cpp")]  # fmt: skip
    command += ["-static"] if os.name == "nt" else ["-fPIC"]
    done = subprocess.run(command, capture_output=True, text=True)
    if done.returncode:
        raise ValueError(f"The C++ controller did not compile:\n{done.stderr}")
    try:
        os.replace(part, library)
    except PermissionError:  # another program built and loaded the same version just now
        part.unlink()
    return library


def load():
    library = ctypes.CDLL(str(build()))
    library.balance_init.argtypes = [c_void_p, c_float, c_uint32]
    library.balance_step.argtypes = [c_void_p, POINTER(Sensors), POINTER(Output)]
    library.balance_target.argtypes = [c_void_p, c_float, c_float]
    for name in ("arm", "disarm", "clear_fault"):
        getattr(library, f"balance_{name}").argtypes = [c_void_p]
    return library


class CppController(Controller):
    """The C++ controller, fed with raw sensor values. It has its own filter.

    Nobody holds the simulated robot upright, so here it arms at once and from a larger lean.
    On the robot it waits for one second within 5 degrees.
    """

    ARM_TILT = np.radians(25)

    def __init__(self, plant):
        self.library = load()
        self.memory = ctypes.create_string_buffer(self.library.balance_size() + 16)
        self.out = Output()
        super().__init__(plant, Law())

    def reset(self):
        self.library.balance_init(self.memory, self.ARM_TILT, 0)
        self.sensors = Sensors()
        self.steps = 0
        self.imu_works = True  # set to False to see what happens when the samples stop

    def act(self, measured, goal=None):
        _, yaw, pitch, rate, encoder = measured
        s = self.sensors
        s.now_us = round(self.steps * self.plant.period * 1e6)
        if self.imu_works:
            s.imu_us = s.now_us
            s.accel_forward, s.accel_up, s.pitch_rate = -np.sin(pitch), np.cos(pitch), rate
        s.left_wheel = (encoder - yaw * TRACK / 2) / RADIUS
        s.right_wheel = (encoder + yaw * TRACK / 2) / RADIUS
        if goal is not None:
            self.library.balance_target(self.memory, goal[0], goal[2])
        self.library.balance_step(self.memory, byref(s), byref(self.out))
        if self.steps == 0:
            self.library.balance_arm(self.memory)
        self.steps += 1
        out = self.out
        self.state = np.array(
            [out.distance, out.pitch, out.yaw, out.speed, out.pitch_rate, out.yaw_rate]
        )
        return np.array([out.right_volts + out.left_volts, out.right_volts - out.left_volts]) / 2

    @property
    def status(self):
        text = STATES[self.out.state]
        return f"{text}: {FAULTS[self.out.fault]}" if self.out.fault else text
