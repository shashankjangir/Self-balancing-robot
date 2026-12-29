"""Control methods that work on any Plant. A Controller is an estimator followed by a law.

    measurements -> [estimator] -> state -> [law] -> inputs

Estimators: Differences (no filter) or KalmanFilter.
Laws: Lqr and Mpc here, Follow in planning.py, Learned in learning.py, and each system's own PID.
"""

import numpy as np
import osqp
from scipy import sparse
from scipy.linalg import expm, solve_discrete_are


def discretise(a, b, period):
    """The same system seen once per step, with the inputs held in between."""
    n, m = b.shape
    both = np.zeros((n + m, n + m))
    both[:n, :n], both[:n, n:] = a, b
    stepped = expm(both * period)
    return stepped[:n, :n], stepped[:n, n:]


class Law:
    """Turns a state into inputs. `goal` is the state to aim for."""

    def reset(self) -> None:
        """Forget the past. Called before each run."""

    def push(self, state, goal) -> np.ndarray:
        raise NotImplementedError


class Controller:
    def __init__(self, plant, law: Law, estimator=None):
        self.plant, self.law = plant, law
        self.estimator = estimator or Differences(plant)
        self.reset()

    def reset(self) -> None:
        self.estimator.reset()
        self.law.reset()
        self._inputs = np.zeros(len(self.plant.limits))

    def act(self, measured, goal=None) -> np.ndarray:
        """The inputs to apply until the next step, from the latest measurements."""
        self.state = self.estimator.update(measured, self._inputs)
        goal = np.zeros(len(self.state)) if goal is None else goal
        inputs = self.law.push(self.plant.wrap(self.state), goal)
        self._inputs = np.clip(inputs, -self.plant.limits, self.plant.limits)
        return self._inputs


class Differences:
    """Takes the sensors at their word, and works out missing speeds from how far they moved."""

    def __init__(self, plant):
        self.plant = plant
        self.reset()

    def reset(self) -> None:
        self._last = None

    def update(self, measured, _inputs) -> np.ndarray:
        last = measured if self._last is None else self._last
        self._last = measured
        state = self.plant.seen.T @ measured
        for speed, sensor in self.plant.rates.items():
            moved = measured[sensor] - last[sensor]
            if np.argmax(self.plant.seen[sensor]) in self.plant.angles:
                moved = (moved + np.pi) % (2 * np.pi) - np.pi
            state[speed] = moved / self.plant.period
        return state


class KalmanFilter:
    """An extended Kalman filter: the filter of cart pendulum lesson 4, linearised at every step.

    That keeps its model right far from upright too, for example during a swing-up.
    """

    def __init__(self, plant, trust=1.0):
        self.plant = plant
        self.trust = trust  # how noisy it believes the sensors are, times their usual noise
        self.reset()

    def reset(self) -> None:
        self.estimate = None

    def update(self, measured, inputs) -> np.ndarray:
        plant, seen = self.plant, self.plant.seen
        noise = np.diag((self.trust * plant.noise) ** 2)
        if self.estimate is None:
            predicted = seen.T @ measured
            covariance = seen.T @ noise @ seen
            covariance += np.diag([0.0 if row.any() else 1.0 for row in seen.T])
        else:
            predicted = plant.step(self.estimate, inputs, plant.period)
            a, b = plant.linearise(self.estimate, inputs)
            step = a * plant.period
            moves = np.eye(len(a)) + step + step @ step / 2
            pushes = b * plant.period + step @ b * plant.period / 2
            unknown = (pushes * plant.unknown_push**2) @ pushes.T
            unknown = unknown + np.diag(np.zeros(len(a)) + plant.unknown_change) ** 2 * plant.period
            covariance = moves @ self.covariance @ moves.T + unknown
        gain = np.linalg.solve(seen @ covariance @ seen.T + noise, seen @ covariance).T
        surprise = measured - seen @ predicted
        for sensor, row in enumerate(seen):
            if np.argmax(row) in plant.angles:
                surprise[sensor] = (surprise[sensor] + np.pi) % (2 * np.pi) - np.pi
        self.estimate = predicted + gain @ surprise
        keep = np.eye(len(predicted)) - gain @ seen
        self.covariance = keep @ covariance @ keep.T + gain @ noise @ gain.T
        return self.estimate


def cost_matrices(tolerances, input_tolerances):
    """Bryson's rule: the price of an error is one over the square of what you tolerate."""
    return np.diag(np.asarray(tolerances) ** -2.0), np.diag(np.asarray(input_tolerances) ** -2.0)


def best_gains(a, b, q, r):
    """LQR's gains, and the cost matrix P (cost to come = s @ P @ s)."""
    p = solve_discrete_are(a, b, q, r)
    return np.linalg.solve(r + b.T @ p @ b, b.T @ p @ a), p


class Lqr(Law):
    def __init__(self, plant, tolerances=None, input_tolerances=None):
        self.plant = plant
        self.configure(
            plant.tolerances if tolerances is None else tolerances,
            plant.input_tolerances if input_tolerances is None else input_tolerances,
        )

    def configure(self, tolerances, input_tolerances) -> None:
        self.tolerances = np.array(tolerances, dtype=float)
        self.input_tolerances = np.array(input_tolerances, dtype=float)
        a, b = discretise(*self.plant.linearise(), self.plant.period)
        self.gains, _ = best_gains(a, b, *cost_matrices(self.tolerances, self.input_tolerances))

    def push(self, state, goal):
        return -self.gains @ self.plant.wrap(state - goal)


class Mpc(Law):
    """The MPC of cart pendulum lesson 6, for any number of states and inputs.

    The motor limits are never broken. The state limits are broken only when nothing else is
    possible, and as little as possible.
    """

    STEP = 0.02  # s between the points of a plan

    def __init__(self, plant, state_limits=None, input_limits=None, horizon=0.5):
        self.plant = plant
        self.configure(
            state_limits or plant.state_limits,
            plant.limits if input_limits is None else input_limits,
            horizon,
        )

    def configure(self, state_limits, input_limits, horizon) -> None:
        plant = self.plant
        self.state_limits = dict(state_limits)
        self.input_limits = np.minimum(input_limits, plant.limits)
        self.horizon = horizon
        self.steps = steps = max(1, round(horizon / self.STEP))
        n, m, k = len(plant.states), len(plant.limits), len(self.state_limits)
        a, b = discretise(*plant.linearise(), self.STEP)
        q, r = cost_matrices(plant.tolerances, plant.input_tolerances)
        _, after = best_gains(a, b, q, r)  # the cost of everything after the plan ends

        # Measure everything in units near its usual size, which the solver needs to work well.
        self._units = 1 / np.sqrt(np.diag(after))
        self._input_units = np.asarray(plant.input_tolerances, dtype=float)
        a = a * self._units / self._units[:, None]
        b = b * self._input_units / self._units[:, None]
        q = q * np.outer(self._units, self._units)
        after = after * np.outer(self._units, self._units)

        # The unknowns: the state at each point, the inputs between points, and how far each
        # point is past the state limits.
        states, inputs, excess = n * (steps + 1), m * steps, k * steps
        cost = sparse.block_diag(
            [sparse.kron(sparse.eye(steps), q), after, sparse.eye(inputs), plant.limit_price * sparse.eye(excess)]
        )
        linear = np.concatenate([np.zeros(states + inputs), np.full(excess, plant.limit_price)])
        moves = sparse.kron(sparse.eye(steps + 1), -sparse.eye(n)) + sparse.kron(
            sparse.diags([np.ones(steps)], [-1]), a
        )
        pushes = sparse.kron(sparse.vstack([sparse.csc_matrix((1, steps)), sparse.eye(steps)]), b)
        self._limited = list(self.state_limits)
        picked = np.eye(n)[self._limited]
        seen = sparse.hstack([sparse.csc_matrix((excess, n)), sparse.kron(sparse.eye(steps), picked)])
        none = sparse.csc_matrix((excess, inputs))
        rows = sparse.bmat(
            [
                [moves, pushes, None],
                [seen, none, -sparse.eye(excess)],
                [seen, none, sparse.eye(excess)],
                [None, sparse.eye(inputs), None],
                [None, None, sparse.eye(excess)],
            ],
            format="csc",
        )
        push = np.tile(self.input_limits / self._input_units, steps)
        free = np.full(excess, np.inf)
        self._low = np.concatenate([np.zeros(states), -free, -free, -push, np.zeros(excess)])
        self._high = np.concatenate([np.zeros(states), free, free, push, free])
        self._spans = slice(states, states + excess), slice(states + excess, states + 2 * excess)
        self._solver = osqp.OSQP()
        self._solver.setup(
            sparse.triu(cost, format="csc"), linear, rows, self._low, self._high,
            verbose=False, max_iter=500,  # so that a hard plan cannot take much longer than usual
        )  # fmt: skip

    def reset(self) -> None:
        """Start the next plan from nothing instead of from the last answer."""
        self._solver.warm_start(x=np.zeros(self._solver.n), y=np.zeros(self._solver.m))

    def plan(self, state, goal):
        """The states and inputs of the best plan from this state."""
        n, m, k = len(self.plant.states), len(self.plant.limits), self._limited
        error = self.plant.wrap(state - goal)
        self._low[:n] = self._high[:n] = -error / self._units
        # The plan is about the goal, but the limits are about the centre.
        edge = np.array([self.state_limits[i] for i in k])
        below, above = self._spans
        self._high[below] = np.tile((edge - goal[k]) / self._units[k], self.steps)
        self._low[above] = np.tile((-edge - goal[k]) / self._units[k], self.steps)
        self._solver.update(l=self._low, u=self._high)
        self.answer = self._solver.solve(raise_error=False)
        if self.answer.info.status != "solved":
            self.reset()  # a poor answer is a poor start: it can spoil every plan after it
        states = self.answer.x[: n * (self.steps + 1)].reshape(-1, n) * self._units + goal
        inputs = self.answer.x[states.size :][: m * self.steps].reshape(-1, m) * self._input_units
        return states, inputs

    def push(self, state, goal):
        for i, limit in self.plant.fail_at.items():
            if i in self.plant.angles and abs(state[i]) > limit:
                return np.zeros(len(self.plant.limits))  # fallen: the linear model is useless
        _, inputs = self.plan(state, goal)
        return np.clip(inputs[0], -self.input_limits, self.input_limits)
