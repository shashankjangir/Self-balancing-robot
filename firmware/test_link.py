"""Compiles the part of the firmware that needs no ESP32 and runs its tests on this computer."""

import shutil
import subprocess
from pathlib import Path

import pytest

HERE = Path(__file__).parent


@pytest.mark.skipif(shutil.which("g++") is None, reason="needs the g++ compiler")
def test_the_radio_link(tmp_path):
    program = tmp_path / "test_link.exe"
    build = ["g++", "-std=c++17", "-O1", "-Wall", "-Wextra", "-Wconversion", "-Werror", "-static"]
    done = subprocess.run([*build, str(HERE / "test_link.cpp"), "-o", str(program)], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    done = subprocess.run([str(program)], capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stdout
