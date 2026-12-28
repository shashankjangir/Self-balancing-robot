"""What the dashboard knows about each balancing system.

To add a system, write a class like CartPendulum and set it in SYSTEMS. The web page
builds its 3D view, controls and plots from these descriptions, so it needs no change.
"""

import sys
from dataclasses import asdict, dataclass, replace
from pathlib import Path

import mujoco
import numpy as np

sys.path.append(str(Path(__file__).parents[1] / "systems" / "cart_pendulum"))
import cart_pendulum  # noqa: E402
import pid  # noqa: E402


@dataclass(frozen=True)
class Control:
    """A number the user can set."""

    id: str
    label: str
    min: float
    max: float
    step: float
    default: float
    unit: str


@dataclass(frozen=True)
class Drive(Control):
    """A control that pushes on the system. Drawn as an arrow on a body, along an axis."""

    body: str = ""
    axis: tuple[float, float, float] = (1, 0, 0)
    negative: str = ""  # button text for pushing each way
    positive: str = ""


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
    gains: list[Control]


class CartPendulum:
    view = {"centre": (0, 0, 0), "width": 2.4}
    drive = Drive(
        "force", "Force on the cart", -10, 10, 0.1, 0, "N",
        body="cart", negative="Push left", positive="Push right",
    )  # fmt: skip
    start = [
        Control("angle", "Pole angle", -180, 180, 1, 1, "°"),
        Control("position", "Cart position", -0.9, 0.9, 0.01, 0, "m"),
        Control("angle_rate", "Pole speed", -360, 360, 5, 0, "°/s"),
        Control("velocity", "Cart speed", -3, 3, 0.1, 0, "m/s"),
    ]
    params = [
        Control("cart_mass", "Cart mass", 0.1, 3, 0.05, cart_pendulum.DEFAULTS.cart_mass, "kg"),
        Control("pole_mass", "Pole mass", 0.05, 1, 0.05, cart_pendulum.DEFAULTS.pole_mass, "kg"),
        Control(
            "pole_length", "Pole length", 0.2, 1.2, 0.05, cart_pendulum.DEFAULTS.pole_length, "m"
        ),
        Control(
            "cart_damping", "Cart friction", 0, 2, 0.05, cart_pendulum.DEFAULTS.cart_damping, "N·s/m"
        ),
        Control(
            "hinge_damping", "Hinge friction", 0, 0.05, 0.001,
            cart_pendulum.DEFAULTS.hinge_damping, "N·m·s/rad",
        ),
        Control("gravity", "Gravity", 0, 20, 0.01, cart_pendulum.DEFAULTS.gravity, "m/s²"),
    ]  # fmt: skip
    readings = [
        Reading("angle", "Pole angle", -180, 180, 1, "°", geom="pole"),
        Reading("position", "Cart position", -1, 1, 3, "m", geom="cart"),
        Reading("force", "Force on the cart", -10, 10, 1, "N"),
    ]

    controllers = [
        Controller(
            "pid",
            "PID",
            [
                Control("angle_p", "Angle P", 0, 100, 1, pid.Gains.angle_p, "N/rad"),
                Control("angle_d", "Angle D", 0, 15, 0.5, pid.Gains.angle_d, "N·s/rad"),
                Control("position_p", "Position P", 0, 0.5, 0.01, pid.Gains.position_p, "rad/m"),
                Control("position_i", "Position I", 0, 0.3, 0.01, pid.Gains.position_i, "rad/m·s"),
                Control("position_d", "Position D", 0, 0.6, 0.01, pid.Gains.position_d, "rad·s/m"),
            ],
        )
    ]
    control_period = cart_pendulum.PERIOD

    def __init__(self):
        self.values = cart_pendulum.DEFAULTS
        self.model = cart_pendulum.load_model()
        self.data = mujoco.MjData(self.model)

    def height(self) -> float:
        """How much height the 3D view must show, in metres."""
        return 2 * self.values.pole_length + 0.15

    def set_param(self, name: str, value: float) -> None:
        self.values = replace(self.values, **{name: value})
        cart_pendulum.apply_params(self.model, self.values)

    def make_controller(self, name: str):
        return {"pid": pid.Pid}[name]()

    def set_gain(self, controller, name: str, value: float) -> None:
        controller.gains = replace(controller.gains, **{name: value})

    def control(self, controller) -> float:
        """The controller's push. It aims for the nearest upright, however often the pole spun."""
        x, theta = self.data.qpos
        return controller.force(x, (theta + np.pi) % (2 * np.pi) - np.pi)

    def set_state(self, start: dict[str, float]) -> None:
        self.data.qpos[:] = start["position"], np.radians(start["angle"])
        self.data.qvel[:] = start["velocity"], np.radians(start["angle_rate"])

    def read(self) -> dict[str, float]:
        x, theta = self.data.qpos
        wrapped = (np.degrees(theta) + 180) % 360 - 180  # upright is 0, hanging is ±180
        return {"angle": wrapped, "position": x, "force": self.data.ctrl[0]}


SYSTEMS = {
    "cart-pendulum": ("Cart pendulum", CartPendulum),
    "two-wheel-robot": ("Two-wheel robot", None),
    "ball-and-plate": ("Ball and plate", None),
    "double-pendulum": ("Double pendulum", None),
    "ballbot": ("Ballbot", None),
}


class Session:
    """One running simulation, controlled by messages from one browser tab."""

    SPEEDS = (0.1, 0.25, 0.5, 1.0)

    def __init__(self, system_id: str):
        self.system = SYSTEMS[system_id][1]()
        self.start = {c.id: c.default for c in self.system.start}
        self.running = False
        self.speed = 1.0
        self.drive = 0.0  # the user's push
        self.controller = None  # None means the user drives alone
        self.gains: list[Control] = []
        self._auto = 0.0  # the controller's push, held until its next step
        self._owed = 0.0  # simulated seconds not yet stepped
        self.reset()

    def reset(self) -> None:
        self.running = False
        self._owed = 0.0
        mujoco.mj_resetData(self.system.model, self.system.data)
        self.system.set_state(self.start)
        self._auto = 0.0
        if self.controller:
            self.controller.reset()
        self._refresh()

    def _apply_push(self) -> None:
        limits = self.system.drive
        self.system.data.ctrl[0] = np.clip(self.drive + self._auto, limits.min, limits.max)

    def _refresh(self) -> None:
        self._apply_push()
        mujoco.mj_forward(self.system.model, self.system.data)

    def advance(self, wall_seconds: float) -> None:
        """Simulate the time that passed, at the chosen speed."""
        if not self.running:
            return
        # After a stall, skip the lost time instead of racing to catch up.
        self._owed += min(wall_seconds, 0.1) * self.speed
        steps = int(self._owed / self.system.model.opt.timestep)
        self._owed -= steps * self.system.model.opt.timestep
        self._step(steps)

    def _step(self, steps: int) -> None:
        model, data = self.system.model, self.system.data
        every = round(self.system.control_period / model.opt.timestep)
        self._apply_push()
        for _ in range(steps):
            if self.controller and round(data.time / model.opt.timestep) % every == 0:
                self._auto = self.system.control(self.controller)
                self._apply_push()
            mujoco.mj_step(model, data)
        if not (np.isfinite(data.qpos).all() and np.isfinite(data.qvel).all()):
            self.reset()
            raise ValueError("The simulation became unstable and was reset.")
        self._refresh()

    def handle(self, message: dict) -> None:
        """Apply one message. Raises ValueError if it makes no sense."""
        match message:
            case {"type": "run", "running": bool(running)}:
                self.running = running
            case {"type": "step"}:
                self.running = False
                self._step(round(0.01 / self.system.model.opt.timestep))
            case {"type": "reset"}:
                self.reset()
            case {"type": "speed", "value": value} if value in self.SPEEDS:
                self.speed = float(value)
            case {"type": "drive", "value": value}:
                self.drive = self._checked(self.system.drive, value)
                self._refresh()
            case {"type": "controller", "id": None}:
                self.controller, self.gains, self._auto = None, [], 0.0
                self._refresh()
            case {"type": "controller", "id": name}:
                chosen = self._find(self.system.controllers, name)
                self.controller = self.system.make_controller(chosen.id)
                self.gains, self._auto = chosen.gains, 0.0
            case {"type": "gain", "id": name, "value": value}:
                gain = self._find(self.gains, name)
                self.system.set_gain(self.controller, name, self._checked(gain, value))
            case {"type": "start", "id": name, "value": value}:
                self.start[name] = self._checked(self._find(self.system.start, name), value)
                self.reset()
            case {"type": "param", "id": name, "value": value}:
                control = self._find(self.system.params, name)
                self.system.set_param(name, self._checked(control, value))
                self._refresh()
            case _:
                raise ValueError("Unknown message.")

    @staticmethod
    def _find(controls, name):
        for control in controls:
            if control.id == name:
                return control
        raise ValueError("Unknown control.")

    @staticmethod
    def _checked(control: Control, value) -> float:
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not np.isfinite(value):
            raise ValueError(f"{control.label} must be a number.")
        return float(np.clip(value, control.min, control.max))

    def describe(self) -> dict:
        """Everything the page needs to draw this system and its controls."""
        system = self.system
        return {
            "type": "scene",
            "view": system.view,
            "drive": asdict(system.drive),
            "start": [asdict(c) for c in system.start],
            "controllers": [asdict(c) for c in system.controllers],
            "params": [asdict(c) for c in system.params],
            "readings": [asdict(r) for r in system.readings],
            "speeds": self.SPEEDS,
        }

    def frame(self) -> dict:
        model, data = self.system.model, self.system.data
        geoms = []
        quat = np.zeros(4)
        for i in range(model.ngeom):
            mujoco.mju_mat2Quat(quat, data.geom_xmat[i])
            geoms.append(
                {
                    "name": model.geom(i).name,
                    "shape": mujoco.mjtGeom(model.geom_type[i]).name.removeprefix("mjGEOM_").lower(),
                    "size": model.geom_size[i].round(5).tolist(),
                    "rgba": model.geom_rgba[i].round(4).tolist(),
                    "pos": data.geom_xpos[i].round(5).tolist(),
                    "quat": quat.round(6).tolist(),  # w, x, y, z
                }
            )
        return {
            "type": "frame",
            "time": round(data.time, 6),
            "running": self.running,
            "readings": {k: round(float(v), 5) for k, v in self.system.read().items()},
            "height": self.system.height(),
            "anchor": data.body(self.system.drive.body).xpos.round(5).tolist(),
            "geoms": geoms,
        }
