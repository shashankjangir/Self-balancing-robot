"""The pieces a system describes itself with, so that the page can draw its controls."""

import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.append(str(Path(__file__).parents[1] / "common"))
from plant import Control  # noqa: E402, F401


@dataclass(frozen=True)
class Drive(Control):
    """A control that pushes on the system by hand. Drawn as an arrow on a body, along an axis."""

    body: str = ""
    axis: tuple[float, float, float] = (1, 0, 0)
    negative: str = ""  # button text for pushing each way
    positive: str = ""
    keys: tuple[str, str] = ("ArrowLeft", "ArrowRight")  # keys that push each way


@dataclass(frozen=True)
class Reading:
    """A number that is plotted. Takes the colour of a drawn part, or of the drive."""

    id: str
    label: str
    min: float
    max: float
    decimals: int
    unit: str
    geom: str = ""


@dataclass(frozen=True)
class Controller:
    """An automatic controller the user can switch on, and its settings."""

    id: str
    name: str
    note: str  # what it does, or what to try with it
    settings: list[Control]


@dataclass(frozen=True)
class Task:
    """Something a policy can be trained to do."""

    id: str
    name: str
    note: str


@dataclass(frozen=True)
class Steering:
    """How a stick drives a system: right and forward, each from -1 to 1, become two speeds."""

    kind: str  # "vehicle": the stick turns it and drives it. "floor": it rolls any way at once
    places: tuple[int, int]  # numbers in the state of what right and forward change
    speeds: tuple[int, int]  # and of how fast those change
    most: tuple[float, float]  # speeds with the stick pushed all the way, in the units of the state
    pick_up: tuple[float, float]  # the most those speeds change in a second
    leash: tuple[float, float]  # how far the goal may run ahead of the system


@dataclass(frozen=True)
class Preset:
    """Physical settings that belong together, such as one kind of ball."""

    name: str
    values: dict[str, float]  # by the id of the setting
