"""Puts any Plant on the dashboard. Each system adds its own controls in view_<system>.py."""

import sys
from dataclasses import replace
from pathlib import Path

from describe import Control, Controller, Preset, Steering, Task

import mujoco
import numpy as np

import control
import learning
from navigation import Navigator, steering_params

SYSTEMS_FOLDER = Path(__file__).parents[1] / "systems"


def si(control_, value):
    """A dashboard value in the units of the code: degrees become radians."""
    return np.radians(value) if control_.unit.startswith("°") else value


class PlantView:
    # Each system sets these.
    folder: str  # its folder in systems/
    plant_class: type
    view: dict  # centre (x, y, z), width and height in metres that the camera shows
    environment = "floor"  # which surroundings the page draws: "bench" or "floor"
    follow = ""  # a body that the camera follows across the floor
    drives: list  # Drive
    start: list[Control]
    params: list[Control]  # ids are the names in the plant's Params
    readings: list
    goals: list[Control] = []  # what the user may ask the controllers to aim for
    steering: Steering | None = None  # for systems that a stick can drive
    presets: list[Preset] = []  # sets of params to choose from
    presets_name = ""
    can_navigate = True  # steer around posts, for systems with steering
    guesses: list[dict] = []  # weights that nobody has measured, for the page to list
    grab: tuple[str, ...]  # bodies that can be dragged with the mouse
    pose_joints: tuple[str, ...]  # joints that dragging moves while the run is paused
    grab_strength = 60.0  # N per m of pull on a grabbed body

    def drive_inputs(self, drives: dict[str, float]) -> np.ndarray:
        """The user's pushes, as inputs of the plant. Here, one drive for each input."""
        return np.array([si(d, drives[d.id]) for d in self.drives])

    def drive_values(self, inputs) -> dict[str, float]:
        """The opposite: inputs of the plant, in the units of the drives."""
        return {d.id: u / si(d, 1.0) for d, u in zip(self.drives, inputs)}

    turns = False  # do the drives' arrows turn with the body they are drawn on?

    def drive_axis(self, drive) -> np.ndarray:
        """Which way a drive's arrow points now."""
        axis = np.array(drive.axis, dtype=float)
        if not self.turns:
            return axis
        ahead = self.data.body(drive.body).xmat.reshape(3, 3)[:, 0]
        yaw = np.arctan2(ahead[1], ahead[0])
        c, s = np.cos(yaw), np.sin(yaw)
        return np.array([c * axis[0] - s * axis[1], s * axis[0] + c * axis[1], axis[2]])

    def start_state(self, start: dict[str, float]) -> np.ndarray:
        raise NotImplementedError

    def read(self) -> dict[str, float]:
        """The numbers that are plotted."""
        raise NotImplementedError

    def goal(self, time: float, goals: dict[str, float]) -> np.ndarray:
        """The state to aim for."""
        return np.zeros(len(self.plant.states))

    def after_pose(self) -> None:
        """Tidy up after the user moved the system by hand while paused."""

    # Controllers. LQR, MPC and learned policies come from common/; a system adds its own with
    # own_controllers and make_law.
    lqr_settings: list[Control] = []  # ids: "tolerance_<state number>" or "input_tolerance"
    mpc_settings: list[Control] = []  # ids: "limit_<state number>", "input_limit" or "horizon"

    def own_controllers(self) -> list[Controller]:
        """At least "pid" first; also "planned" and others."""
        return []

    def make_law(self, name: str) -> control.Law:
        """Build one of own_controllers. The estimator is added by this class."""
        raise NotImplementedError

    def change_law(self, law, name: str, value: float) -> None:
        """Change a setting of one of own_controllers."""

    def __init__(self):
        self.navigator = None
        if self.steering and self.can_navigate:
            self.navigator = Navigator(self.steering.kind == "vehicle")
        self.navigating = False
        self.plant = self.plant_class()
        self.true_plant = self.plant_class()  # with the user's physical settings
        self.values = {c.id: c.default for c in self.params}
        self.goal_values = {c.id: c.default for c in self.goals}
        self.noise = {c.id: c.default for c in self.sensors}
        self.filter_on = True
        self.let_go()
        self._load()

    has_filter = True
    sensors = [Control("level", "Sensor noise", 0, 5, 0.1, 0, "× usual")]

    @property
    def control_period(self):
        return self.plant.period

    def _load(self) -> None:
        self.model = self.true_plant.load()
        self.data = mujoco.MjData(self.model)

    def height(self) -> float:
        return self.view["height"]

    def set_param(self, name: str, value: float) -> None:
        """Rebuild the model with a new physical value, and carry on from the same place."""
        old = self.data
        self.values[name] = value
        self.true_plant.params = replace(self.true_plant.params, **{name: value})
        self._load()
        self.data.qpos[:], self.data.qvel[:], self.data.time = old.qpos, old.qvel, old.time
        self.data.ctrl[:] = old.ctrl
        if self.model.na:
            self.data.act[:] = old.act

    def policy_path(self, task: str) -> Path:
        return SYSTEMS_FOLDER / self.folder / "results" / f"policy_{task}.npz"

    @property
    def tasks(self) -> list[Task]:
        tasks = [
            Task(key, key.replace("-", " ").capitalize(), note)
            for key, note in self.plant.tasks.items()
        ]
        if self.navigator:
            sensor = "scanning IR" if self.navigator.vehicle else "360° LiDAR"
            tasks.append(Task("navigate", "Navigate", f"Tune speed, clearance, braking and motion prediction with {sensor}."))
        return tasks

    @property
    def controllers(self) -> list[Controller]:
        shared = [
            Controller("lqr", "LQR", "Say how much error and effort you accept. The maths finds "
                       "the gains.", self.lqr_settings),
            Controller("mpc", "MPC", "Plans ahead at every step and keeps within these limits "
                       "when it can.", self.mpc_settings),
        ]  # fmt: skip
        if self.navigator:
            shared.append(Controller("navigate", "Navigate", "Steer around posts to a target with LQR balance.", []))
        learned = [
            Controller(f"learned-{task.id}", f"Learned: {task.name.lower()}",
                       "Follows the policy that you trained under Training. It keeps up with a "
                       "training run that is still going.", [])
            for task in self.tasks
        ]  # fmt: skip
        return [*self.own_controllers(), *shared, *learned]

    def make_controller(self, name: str) -> control.Controller:
        learned_navigation = name == "learned-navigate"
        if name in ("navigate", "learned-navigate") and self.navigator:
            from navigation import DEFAULT
            params = DEFAULT.copy()
            if name == "learned-navigate":
                path = self.policy_path("navigate")
                if not path.exists():
                    raise ValueError("Train navigation first.")
                with np.load(path) as policy:
                    params = steering_params(policy["params"])
            self.navigator.params = params
            name = "lqr"
        if name.startswith("learned-"):
            path = self.policy_path(name.removeprefix("learned-"))
            if not path.exists():
                raise ValueError("There is no trained policy yet. Start a run under Training first.")
            law = learning.Learned(self.plant, learning.Policy.load(self.plant, path))
            law.path, law.saved = path, path.stat().st_mtime
        elif name == "lqr":
            law = control.Lqr(self.plant)
        elif name == "mpc":
            law = control.Mpc(self.plant)
        else:
            law = self.make_law(name)
        if learned_navigation:
            law.course_saved = path.stat().st_mtime_ns
        return control.Controller(self.plant, law, self._estimator())

    def _estimator(self):
        kind = control.KalmanFilter if self.filter_on else control.Differences
        return kind(self.plant)

    def set_filter(self, on: bool, controller) -> None:
        self.filter_on = on
        if controller:
            controller.estimator = self._estimator()

    def change_setting(self, controller, name: str, value: float) -> None:
        law = controller.law
        kind, _, number = name.rpartition("_")
        if type(law) is control.Lqr:
            setting = next(c for c in self.lqr_settings if c.id == name)
            tolerances, inputs = law.tolerances.copy(), law.input_tolerances
            if kind == "tolerance":
                tolerances[int(number)] = si(setting, value)
                for twin in self.twins.get(int(number), ()):
                    tolerances[twin] = si(setting, value)
            else:
                inputs = np.full_like(inputs, value)
            law.configure(tolerances, inputs)
        elif type(law) is control.Mpc:
            setting = next(c for c in self.mpc_settings if c.id == name)
            limits, inputs, horizon = dict(law.state_limits), law.input_limits, law.horizon
            if kind == "limit":
                for i in (int(number), *self.twins.get(int(number), ())):
                    limits[i] = si(setting, value)
            elif name == "input_limit":
                inputs = np.minimum(np.full_like(inputs, si(setting, value)), self.plant.limits)
            else:
                horizon = value
            law.configure(limits, inputs, horizon)
        else:
            self.change_law(law, name, value)

    twins: dict[int, tuple[int, ...]] = {}  # numbers in the state that share a slider, like x and y

    # Driving with a stick. The stick asks for speeds; the goal moves along with them.

    def let_go(self) -> None:
        """Forget where the stick has taken the goal."""
        self.stick = np.zeros(2)  # right and forward, from -1 to 1
        self._gone = np.zeros(2)  # how far the goal has been moved
        self._going = np.zeros(2)  # and how fast it moves now

    def aim(self) -> np.ndarray:
        """The state to aim for in this control step."""
        if self.navigating:
            self.navigator.update(self)
            goal = np.zeros(len(self.plant.states))
        else:
            goal = self.goal(self.data.time, self.goal_values)
        steering = self.steering
        if steering is None:
            return goal
        change = np.array(steering.pick_up) * self.control_period
        wanted = self.stick * steering.most
        self._going += np.clip(wanted - self._going, -change, change)
        self._gone += self._going * self.control_period
        places, speeds = list(steering.places), list(steering.speeds)
        if self._going.any():
            # Something may hold the system back. Do not let the goal run away from it.
            state = self.true_plant.read(self.model, self.data)
            ahead = goal.copy()
            ahead[places] += self._gone
            ahead = self.plant.wrap(ahead - state)[places]
            self._gone -= ahead - np.clip(ahead, -np.array(steering.leash), steering.leash)
        goal[places] += self._gone
        goal[speeds] += self._going
        return goal

    def control(self, controller, rng) -> np.ndarray:
        measured = self.true_plant.measure(self.model, self.data)
        measured = measured + self.noise["level"] * self.plant.noise * rng.standard_normal(len(measured))
        return controller.act(measured, self.aim())

    def mode(self, controller) -> str:
        """What the controller is doing, in a few words, or nothing."""
        stages = {"before": "Getting ready", "motion": "Following the plan", "after": "Holding"}
        return stages.get(getattr(controller.law, "stage", ""), "")

    def refresh_policy(self, controller) -> None:
        """Pick up a better policy from a training run that is still going."""
        if hasattr(controller.law, "course_saved"):
            path = self.policy_path("navigate")
            if path.exists() and path.stat().st_mtime_ns != controller.law.course_saved:
                with np.load(path) as saved:
                    self.navigator.params = steering_params(saved["params"])
                controller.law.course_saved = path.stat().st_mtime_ns
            return
        path = getattr(controller.law, "path", None)
        if path and path.exists() and path.stat().st_mtime != controller.law.saved:
            controller.law.saved = path.stat().st_mtime
            controller.law.policy = learning.Policy.load(self.plant, path)

    def set_state(self, start: dict[str, float]) -> None:
        self.true_plant.write(self.model, self.data, self.start_state(start))

    def apply(self, inputs) -> None:
        self.true_plant.apply(self.data, np.clip(inputs, -self.plant.limits, self.plant.limits))
