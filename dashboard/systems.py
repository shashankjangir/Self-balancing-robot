"""The five balancing systems and SILy on the dashboard, and the simulation that one browser tab runs."""

import importlib
import sys
from dataclasses import asdict, replace
from pathlib import Path

from describe import Control, Controller, Drive, Reading

import mujoco
import numpy as np

from plant_view import PlantView, si

SYSTEMS_FOLDER = Path(__file__).parents[1] / "systems"
sys.path.append(str(SYSTEMS_FOLDER / "cart_pendulum"))
import cart_pendulum  # noqa: E402
import cart_plant  # noqa: E402
import kalman  # noqa: E402
import lqr  # noqa: E402
import mpc  # noqa: E402
import pid  # noqa: E402
import swing_up  # noqa: E402


class CartPendulum(PlantView):
    folder = "cart_pendulum"
    plant_class = cart_plant.CartPendulum
    view = {"centre": (0, 0, 0), "width": 2.4}
    environment = "bench"
    drives = [
        Drive("force", "Force on the cart", -10, 10, 0.1, 0, "N",
              body="cart", negative="Push left", positive="Push right"),
    ]  # fmt: skip
    grab = ("cart", "pole")
    pose_joints = ("slide", "hinge")
    grab_strength = 30.0
    has_filter = False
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

    sensors = [
        Control("angle", "Angle sensor noise", 0, 2, 0.05, 0, "°"),
        Control("position", "Position sensor noise", 0, 10, 0.5, 0, "mm"),
    ]
    designed = [
        Controller(
            "pid",
            "PID",
            "Two loops, one inside the other.",
            [
                Control("angle_p", "Angle P", 0, 100, 1, pid.Gains.angle_p, "N/rad"),
                Control("angle_d", "Angle D", 0, 15, 0.5, pid.Gains.angle_d, "N·s/rad"),
                Control("position_p", "Position P", 0, 0.5, 0.01, pid.Gains.position_p, "rad/m"),
                Control("position_i", "Position I", 0, 0.3, 0.01, pid.Gains.position_i, "rad/m·s"),
                Control("position_d", "Position D", 0, 0.6, 0.01, pid.Gains.position_d, "rad·s/m"),
            ],
        ),
        Controller(
            "lqr",
            "LQR",
            "Say how much error and force you accept. The maths finds the gains.",
            [
                Control(
                    "position", "Accepted cart error", 0.02, 0.5, 0.01, lqr.Tolerances.position, "m"
                ),
                Control("angle", "Accepted lean", 1, 20, 0.5, lqr.Tolerances.angle, "°"),
                Control("force", "Accepted force", 0.5, 10, 0.5, lqr.Tolerances.force, "N"),
            ],
        ),
        Controller(
            "lqr-kalman",
            "LQR with Kalman filter",
            "Made for noisy sensors. These say how far off the filter believes each source is.",
            [
                Control("angle", "Believed angle noise", 0.05, 2, 0.05, kalman.Trust.angle, "°"),
                Control(
                    "position", "Believed position noise", 0.0005, 0.01, 0.0005,
                    kalman.Trust.position, "m",
                ),
                Control("push", "Believed unknown push", 0.1, 10, 0.1, kalman.Trust.push, "N"),
            ],
        ),
        Controller(
            "mpc",
            "MPC",
            "Plans ahead at every step and keeps within these limits when it can. Start near the "
            "end of the rail, leaning outwards, and compare it with LQR.",
            [
                Control("position", "Cart limit", 0.1, 0.95, 0.05, mpc.Limits.position, "m"),
                Control("lean", "Lean limit", 1, 40, 1, mpc.Limits.lean, "°"),
                Control("force", "Force limit", 1, 10, 0.5, mpc.Limits.force, "N"),
                Control("horizon", "Look-ahead", 0.02, 1, 0.02, mpc.HORIZON, "s"),
            ],
        ),
        Controller(
            "energy",
            "Swing-up by energy",
            "Pushes in time with the swing, then balances. Set the start pole angle to 180° to "
            "begin hanging.",
            [],
        ),
        Controller(
            "planned",
            "Swing-up by plan",
            "Follows a saved motion, then balances. If the pole is swinging, it stops the swing "
            "first. Set the start pole angle to 180° to begin hanging.",
            [],
        ),
    ]  # fmt: skip

    @property
    def controllers(self):
        learned = [c for c in super().controllers if c.id.startswith("learned-")]
        return [*self.designed, *learned]

    def height(self) -> float:
        """How much height the 3D view must show, in metres."""
        return 2 * self.true_plant.params.pole_length + 0.15

    def start_state(self, start):
        return np.array([start["position"], np.radians(start["angle"]),
                         start["velocity"], np.radians(start["angle_rate"])])  # fmt: skip

    def make_controller(self, name: str):
        if name.startswith("learned-"):
            return super().make_controller(name)
        return {
            "pid": pid.Pid,
            "lqr": lqr.Lqr,
            "lqr-kalman": kalman.LqrKalman,
            "mpc": mpc.Mpc,
            "energy": swing_up.EnergySwingUp,
            "planned": swing_up.PlannedSwingUp,
        }[name]()

    def change_setting(self, controller, name: str, value: float) -> None:
        change = {name: value}
        match controller:
            case pid.Pid():
                controller.gains = replace(controller.gains, **change)
            case lqr.Lqr():
                controller.tolerances = replace(controller.tolerances, **change)
            case kalman.LqrKalman():
                controller.filter.trust = replace(controller.filter.trust, **change)
            case mpc.Mpc() if name == "horizon":
                controller.configure(controller.limits, value)
            case mpc.Mpc():
                controller.configure(replace(controller.limits, **change), controller.horizon)

    def control(self, controller, rng):
        """The controller's push, from noisy measurements.

        It aims for the nearest upright, however often the pole spun.
        """
        x, theta = self.data.qpos
        x += self.noise["position"] / 1000 * rng.standard_normal()
        theta += np.radians(self.noise["angle"]) * rng.standard_normal()
        theta = cart_pendulum.wrap(theta)
        if hasattr(controller, "act"):
            return controller.act(np.array([x, theta]))
        return np.array([controller.force(x, theta)])

    def mode(self, controller) -> str:
        if hasattr(controller, "law"):
            return super().mode(controller)
        if isinstance(controller, swing_up.SwingUp):
            return "Balancing" if controller.balancing else "Swinging up"
        return ""

    def refresh_policy(self, controller) -> None:
        if hasattr(controller, "law"):
            super().refresh_policy(controller)

    def read(self) -> dict[str, float]:
        x, theta = self.data.qpos
        wrapped = (np.degrees(theta) + 180) % 360 - 180  # upright is 0, hanging is ±180
        return {"angle": wrapped, "position": x, "force": self.data.ctrl[0]}


def view_of(folder):
    """The View class in view_<folder>.py, or None while that system is not built."""
    if not Path(__file__).with_name(f"view_{folder}.py").exists():
        return None
    return importlib.import_module(f"view_{folder}").View


SYSTEMS = {
    "cart-pendulum": ("Cart pendulum", CartPendulum),
    "two-wheel-robot": ("Two-wheel robot", view_of("two_wheel_robot")),
    "ball-and-plate": ("Ball and plate", view_of("ball_and_plate")),
    "double-pendulum": ("Double pendulum", view_of("double_pendulum")),
    "ballbot": ("Ballbot", view_of("ballbot")),
    "sily": ("SILy", view_of("sily")),
}


STICK = Control("stick", "The stick", -1, 1, 0.01, 0, "")


class Session:
    """One running simulation, controlled by messages from one browser tab."""

    SPEEDS = (0.1, 0.25, 0.5, 1.0)
    STICK_LIFE = 0.5  # s without news of the stick after which it counts as let go

    def __init__(self, system_id: str):
        self.id = system_id
        self.system = SYSTEMS[system_id][1]()
        self.start = {c.id: c.default for c in self.system.start}
        self.running = False
        self.speed = 1.0
        self.drives = {d.id: 0.0 for d in self.system.drives}  # the user's pushes
        self.controller = None  # None means the user drives alone
        self.settings: list[Control] = []
        self._none = np.zeros(len(self.system.plant.limits))
        self._auto = self._none  # the controller's push, held until its next step
        self._owed = 0.0  # simulated seconds not yet stepped
        self._stick_age = 0.0  # s since the last news of the stick
        self._grab = None  # (body, the point held in the body's own coordinates, where to pull it)
        self.reset()

    def reset(self) -> None:
        self.running = False
        self._owed = 0.0
        mujoco.mj_resetData(self.system.model, self.system.data)
        self.system.set_state(self.start)
        self.system.let_go()
        if self.system.navigating:
            self.system.navigator.reset()
            self.system._gone[:] = self.system.true_plant.read(self.system.model, self.system.data)[list(self.system.steering.places)]
        self._auto = self._none
        self._rng = np.random.default_rng(0)  # the same noise in every run, so runs compare
        if self.controller:
            self.controller.reset()
        self._refresh()

    def _apply_push(self) -> None:
        self.system.apply(self.system.drive_inputs(self.drives) + self._auto)

    def _refresh(self) -> None:
        self._apply_push()
        mujoco.mj_forward(self.system.model, self.system.data)

    def advance(self, wall_seconds: float) -> None:
        """Simulate the time that passed, at the chosen speed."""
        if not self.running:
            return
        self._stick_age += wall_seconds
        if not self.system.navigating and self._stick_age > self.STICK_LIFE:
            self.system.stick = np.zeros(2)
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
                self._auto = self.system.control(self.controller, self._rng)
                self._apply_push()
            if self._grab:
                self._pull()
            mujoco.mj_step(model, data)
        data.qfrc_applied[:] = 0
        if not (np.isfinite(data.qpos).all() and np.isfinite(data.qvel).all()):
            self.reset()
            raise ValueError("The simulation became unstable and was reset.")
        self._refresh()

    # Dragging with the mouse.

    def _held_point(self) -> np.ndarray:
        body, point, _ = self._grab
        data = self.system.data
        return data.xpos[body] + data.xmat[body].reshape(3, 3) @ point

    def _pull(self) -> None:
        """Pull on the held point like a spring with some damping, for one step."""
        model, data = self.system.model, self.system.data
        body, _, target = self._grab
        point = self._held_point()
        jacobian = np.zeros((3, model.nv))
        mujoco.mj_jac(model, data, jacobian, None, point, body)
        stretch = target - point
        stretch *= min(1, 0.5 / (np.linalg.norm(stretch) + 1e-9))  # no stronger than at 0.5 m
        strength = self.system.grab_strength
        force = strength * stretch - 0.1 * strength * (jacobian @ data.qvel)
        data.qfrc_applied[:] = jacobian.T @ force

    def _pose(self) -> None:
        """While paused, move the system so that the held point goes to the mouse."""
        system, (body, _, target) = self.system, self._grab
        model, data = system.model, system.data
        dofs = [
            i for i in range(model.nv) if model.joint(model.dof_jntid[i]).name in system.pose_joints
        ]
        for _ in range(20):
            jacobian = np.zeros((3, model.nv))
            point = self._held_point()
            mujoco.mj_jac(model, data, jacobian, None, point, body)
            j = jacobian[:, dofs]
            move = np.zeros(model.nv)
            step = j.T @ np.linalg.solve(j @ j.T + 1e-3 * np.eye(3), target - point)
            move[dofs] = np.clip(step, -0.3, 0.3)
            mujoco.mj_integratePos(model, data.qpos, move, 1)
            for i in np.flatnonzero(model.jnt_limited):
                if model.jnt_type[i] in (mujoco.mjtJoint.mjJNT_HINGE, mujoco.mjtJoint.mjJNT_SLIDE):
                    spot = model.jnt_qposadr[i]
                    data.qpos[spot] = np.clip(data.qpos[spot], *model.jnt_range[i])
            mujoco.mj_kinematics(model, data)
            mujoco.mj_comPos(model, data)
        data.qvel[:] = 0
        system.after_pose()
        self._auto = self._none
        if self.controller:
            self.controller.reset()  # it did not see the move
        self._refresh()

    def _take(self, geom: int, at) -> None:
        model, data = self.system.model, self.system.data
        if not 0 <= geom < model.ngeom:
            raise ValueError("Unknown part.")
        body = int(model.geom_bodyid[geom])
        if model.body(body).name not in self.system.grab:
            raise ValueError("That part cannot be moved.")
        at = self._place(at)
        self._grab = body, data.xmat[body].reshape(3, 3).T @ (at - data.xpos[body]), at

    @staticmethod
    def _place(point) -> np.ndarray:
        numbers = isinstance(point, list) and len(point) == 3
        if not numbers or not all(type(v) in (int, float) and abs(v) < 1000 for v in point):
            raise ValueError("A place needs three numbers.")
        return np.array(point, dtype=float)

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
            case {"type": "drive", "id": name, "value": value}:
                self.drives[name] = self._checked(self._find(self.system.drives, name), value)
                self._refresh()
            case {"type": "grab", "geom": int(geom), "at": at}:
                self._take(geom, at)
            case {"type": "drag", "to": to}:
                if self._grab:
                    self._grab = *self._grab[:2], self._place(to)
                    if not self.running:
                        self._pose()
            case {"type": "release"}:
                self._grab = None
                self.system.data.qfrc_applied[:] = 0
            case {"type": "course", "goal": goal, "posts": posts} if self.system.navigator:
                self.system.navigator.configure(goal, posts, message.get("scenario", "static"))
            case {"type": "controller", "id": None}:
                if self.system.navigating:
                    self.system.let_go()
                    self.system.navigating = False
                self.controller, self.settings, self._auto = None, [], self._none
                self._refresh()
            case {"type": "controller", "id": name}:
                chosen = self._find(self.system.controllers, name)
                self.controller = self.system.make_controller(chosen.id)
                self.settings, self._auto = chosen.settings, self._none
                navigating = name in ("navigate", "learned-navigate")
                if self.system.navigating or navigating:
                    self.system.let_go()
                self.system.navigating = navigating
                if navigating:
                    self.system.navigator.reset()
                    state = self.system.true_plant.read(self.system.model, self.system.data)
                    self.system._gone[:] = state[list(self.system.steering.places)]
            case {"type": "setting", "id": name, "value": value}:
                setting = self._find(self.settings, name)
                self.system.change_setting(self.controller, name, self._checked(setting, value))
            case {"type": "goal", "id": name, "value": value}:
                goal = self._find(self.system.goals, name)
                self.system.goal_values[name] = self._checked(goal, value)
            case {"type": "steer", "right": right, "forward": forward} if self.system.steering:
                if self.system.navigating:
                    return
                stick = np.array([self._checked(STICK, right), self._checked(STICK, forward)])
                self.system.stick = stick / max(1.0, np.linalg.norm(stick))
                self._stick_age = 0.0
            case {"type": "filter", "on": bool(on)} if self.system.has_filter:
                self.system.set_filter(on, self.controller)
            case {"type": "sensor", "id": name, "value": value}:
                control = self._find(self.system.sensors, name)
                self.system.noise[name] = self._checked(control, value)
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

    def refresh_policy(self) -> None:
        if self.controller:
            self.system.refresh_policy(self.controller)

    def policy_paths(self) -> dict[str, Path]:
        return {task.id: self.system.policy_path(task.id) for task in self.system.tasks}

    def describe(self) -> dict:
        """Everything the page needs to draw this system and its controls."""
        system, model = self.system, self.system.model
        return {
            "type": "scene",
            "id": self.id,
            "environment": system.environment,
            "follow": bool(system.follow),
            "view": {**system.view, "height": system.height()},
            "drives": [asdict(d) for d in system.drives],
            "goals": [asdict(c) for c in system.goals],
            "start": [asdict(c) for c in system.start],
            "controllers": [asdict(c) for c in system.controllers],
            "sensors": [asdict(c) for c in system.sensors],
            "hasFilter": system.has_filter,
            "steering": system.steering.kind if system.steering else None,
            "presets": [asdict(p) for p in system.presets],
            "presetsName": system.presets_name,
            "canNavigate": system.navigator is not None,
            "guesses": system.guesses,
            "params": [asdict(c) for c in system.params],
            "readings": [asdict(r) for r in system.readings],
            "tasks": [asdict(t) for t in system.tasks],
            "grabbable": [
                i for i in range(model.ngeom)
                if model.body(model.geom_bodyid[i]).name in system.grab
            ],
            "speeds": self.SPEEDS,
        }  # fmt: skip

    def training_frame(self, sample, mode):
        """Use MuJoCo only for geometry and readings. The trainer already stepped physics."""
        if "frame" in sample:
            stats = {k: v for k, v in sample.items() if k not in ("pose", "inputs", "sent", "frame")}
            stats["success"] = stats.pop("timeout")
            return {**sample["frame"], "running": True, "mode": mode, "attempt": stats}
        system = self.system
        system.true_plant.write(system.model, system.data, sample["pose"])
        self._auto = sample["inputs"]
        system.data.time = sample["seconds"]
        self._refresh()
        stats = {k: v for k, v in sample.items() if k not in ("pose", "inputs", "sent")}
        return {**self.frame(), "running": True, "mode": mode, "attempt": stats}

    def frame(self) -> dict:
        system, model, data = self.system, self.system.model, self.system.data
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
        centre = np.array(system.view["centre"], dtype=float)
        if system.follow:
            centre[:2] += data.body(system.follow).xpos[:2]
        grab = None
        if self._grab:
            grab = {"from": self._held_point().round(4).tolist(), "to": self._grab[2].tolist()}
        applied = np.clip(
            system.drive_inputs(self.drives) + self._auto, -system.plant.limits, system.plant.limits
        )
        return {
            "type": "frame",
            "time": round(data.time, 6),
            "running": self.running,
            "readings": {k: round(float(v), 5) for k, v in system.read().items()},
            "height": system.height(),
            "drives": {k: round(float(v), 4) for k, v in system.drive_values(applied).items()},
            "anchors": {
                d.id: {
                    "pos": data.body(d.body).xpos.round(5).tolist(),
                    "axis": np.round(system.drive_axis(d), 4).tolist(),
                }
                for d in system.drives
            },
            "centre": centre.round(4).tolist(),
            "grab": grab,
            "mode": system.mode(self.controller) if self.controller else "",
            **({"navigation": system.navigator.frame(data.qpos[:2]),
                "mode": system.navigator.status} if system.navigating else {}),
            "geoms": geoms,
        }
