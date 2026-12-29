"""What every balancing system has in common, and how a controller is run on it.

A system is a Plant: hand-derived equations, a MuJoCo model, sensors and limits. The methods in
control.py, planning.py and learning.py work on any Plant, so each is written only once.
"""

from dataclasses import dataclass

import mujoco
import numpy as np

TIMESTEP = 0.001  # s, one step of the simulation


@dataclass(frozen=True)
class Control:
    """A number that can be set on the dashboard."""

    id: str
    label: str
    min: float
    max: float
    step: float
    default: float
    unit: str


class Plant:
    """One system. Upright and still at the centre is the state with every number 0."""

    states: tuple[str, ...]  # what each number in the state is, with its unit
    angles: tuple[int, ...] = ()  # which of them are angles that can go all the way round
    limits: np.ndarray  # the largest input each motor accepts
    period = 0.004  # s between control steps: 250 times a second

    seen: np.ndarray  # the sensors measure seen @ state
    noise: np.ndarray  # typical random error of each sensor
    rates: dict[int, int]  # speeds without a sensor: {number in the state: sensor to follow}

    tolerances: np.ndarray  # LQR and MPC: errors of these sizes are equally bad (inf: ignore)
    input_tolerances: np.ndarray  # the same for the inputs
    state_limits: dict[int, float]  # MPC keeps these numbers in the state within these limits
    limit_price = 100.0  # MPC: the price of passing them, far above that of any ordinary error
    unknown_push: np.ndarray  # Kalman filter: inputs that the model may not know about
    unknown_change = 0.0  # the same for the state itself, per second: pushes that no motor could make

    def __init__(self, params=None):
        self.params = params or self.Params()

    # Each system writes these.

    def xml(self) -> str:
        """The MuJoCo model for the present parameters."""
        raise NotImplementedError

    def derivatives(self, state, inputs):
        """Time derivative of the state. Also takes many at once: shapes (n, ...) and (m, ...)."""
        raise NotImplementedError

    def read(self, model, data) -> np.ndarray:
        """The true state of the simulation."""
        raise NotImplementedError

    def write(self, model, data, state) -> None:
        """Put the simulation in a state."""
        raise NotImplementedError

    def apply(self, data, inputs) -> None:
        data.ctrl[:] = inputs

    def measure(self, model, data) -> np.ndarray:
        """What perfect sensors would say."""
        return self.seen @ self.read(model, data)

    # Learning. A system may replace these.

    tasks = {"balance": "Start with a lean and stay upright"}
    fail_at: dict[int, float]  # training stops a try when these numbers in the state pass these

    def start_states(self, task, count, rng):
        """Random starts for training, shape (n, count)."""
        raise NotImplementedError

    def reward(self, state, inputs, task):
        """How good each moment is, from 0 to 1."""
        cost = np.sum((state / _column(self.tolerances, state)) ** 2, axis=0)
        cost = cost + np.sum((inputs / _column(self.input_tolerances, inputs)) ** 2, axis=0)
        return np.exp(-cost / 20)

    def failed(self, state, task):
        return np.any([np.abs(state[i]) > limit for i, limit in self.fail_at.items()], axis=0)

    # The rest works for every system.

    def load(self) -> mujoco.MjModel:
        return mujoco.MjModel.from_xml_string(self.xml())

    def wrap(self, state):
        """The same state, with every full turn taken off its angles."""
        state = np.array(state, dtype=float)
        for i in self.angles:
            state[i] = (state[i] + np.pi) % (2 * np.pi) - np.pi
        return state

    def linearise(self, state=None, inputs=None):
        """A and B in d(change)/dt = A @ change + B @ extra input, for small changes.

        For many states at once, shaped (n, k), the results are shaped (n, n, k) and (n, m, k).
        """
        n, m, eps = len(self.states), len(self.limits), 1e-6
        state = np.zeros(n) if state is None else np.asarray(state, dtype=float)
        inputs = np.zeros((m, *state.shape[1:])) if inputs is None else np.asarray(inputs, float)
        both = np.concatenate([state, inputs])
        # Every number nudged up and down, all worked out in one call.
        nudges = eps * np.eye(n + m).reshape(n + m, *[1] * (both.ndim - 1), n + m)
        up, down = both[..., None] + nudges, both[..., None] - nudges
        slope = self.derivatives(up[:n], up[n:]) - self.derivatives(down[:n], down[n:])
        slope = np.moveaxis(slope / (2 * eps), -1, 1)
        return slope[:, :n], slope[:, n:]

    def step(self, state, inputs, seconds):
        """The state a short time later, by the classic fourth-order Runge-Kutta rule."""
        k1 = self.derivatives(state, inputs)
        k2 = self.derivatives(state + seconds / 2 * k1, inputs)
        k3 = self.derivatives(state + seconds / 2 * k2, inputs)
        k4 = self.derivatives(state + seconds * k3, inputs)
        return state + seconds / 6 * (k1 + 2 * k2 + 2 * k3 + k4)


def _column(values, like):
    return np.asarray(values).reshape(-1, *[1] * (like.ndim - 1))


def simulate(
    plant, controller, start, duration, noise=0.0, seed=0, world=None, disturb=None, goal=None
):
    """Run a controller. Returns times, true states and inputs at every 1 ms step.

    noise    multiplies the plant's usual sensor noise; 0 means perfect sensors
    world    a Plant with other parameters to simulate, without telling the controller
    disturb  a function (time, model, data) that may push on the simulation
    goal     a function of time giving the state to aim for
    """
    rng = np.random.default_rng(seed)
    world = world or plant
    model = world.load()
    data = mujoco.MjData(model)
    world.write(model, data, np.asarray(start, dtype=float))
    mujoco.mj_forward(model, data)
    controller.reset()
    every = round(plant.period / TIMESTEP)
    inputs = np.zeros(len(plant.limits))
    times, states, pushes = [], [], []
    for step in range(round(duration / TIMESTEP) + 1):
        if step % every == 0:
            measured = world.measure(model, data)
            measured = measured + noise * plant.noise * rng.standard_normal(len(plant.noise))
            inputs = controller.act(measured, None if goal is None else goal(data.time))
            world.apply(data, inputs)
        times.append(data.time)
        states.append(world.read(model, data))
        pushes.append(inputs)
        if disturb:
            disturb(data.time, model, data)
        mujoco.mj_step(model, data)
    return np.array(times), np.array(states), np.array(pushes)


def settled_after(times, states, limits):
    """Seconds until every chosen number stays within its limit for good, or infinity.

    limits: {number in the state: largest error}
    """
    outside = np.any([np.abs(states[:, i]) > limit for i, limit in limits.items()], axis=0)
    last = np.flatnonzero(outside)
    if not len(last):
        return 0.0
    return np.inf if last[-1] == len(times) - 1 else float(times[last[-1] + 1])
