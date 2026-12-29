"""MPC of the cart pendulum: plan the next half second, push for 4 ms, then plan again.

Every plan has the lowest cost, counted as in LQR, among those that respect the limits:
    force: never broken
    cart position and lean: broken only when nothing else is possible, and as little as possible
"""

from dataclasses import dataclass

import numpy as np
import osqp
from scipy import sparse
from scipy.linalg import solve_discrete_are

import cart_pendulum as cp
from lqr import Tolerances, cost_matrices

STEP = 0.02  # s between the points of a plan
HORIZON = 0.5  # s that a plan looks ahead
UNITS = np.array([0.1, 0.1, 0.5, 0.5])  # keeps the solver's numbers near 1
FORCE_UNIT = 2.0  # N
# The price of going past a limit, far above the price of any ordinary error.
EXCESS, EXCESS_SQUARED = 100.0, 100.0
GIVE_UP = np.radians(60)  # the pole has fallen, and the linear model says nothing useful


@dataclass(frozen=True)
class Limits:
    force: float = cp.MAX_FORCE  # N
    position: float = 0.9  # m either side of the centre; the rail ends at 1 m
    lean: float = 30.0  # degrees


class Mpc:
    def __init__(
        self, limits: Limits = Limits(), horizon: float = HORIZON, tolerances: Tolerances = Tolerances()
    ):
        self.tolerances = tolerances
        self.configure(limits, horizon)
        self.reset()

    def configure(self, limits: Limits, horizon: float) -> None:
        """Set the limits, and how many seconds ahead to plan."""
        self.limits, self.horizon = limits, horizon
        self.steps = max(1, round(horizon / STEP))
        self._build()

    def reset(self) -> None:
        """Forget the past. Call before each run."""
        self._speeds = cp.Speeds()
        self._solver.warm_start(x=np.zeros(self._size), y=np.zeros(len(self._low)))

    def _build(self) -> None:
        """Write the plan as: minimise cost, with every row of `rows @ unknowns` within bounds.

        The unknowns are the state at each point, the force between points, and how far each
        point is past the position and lean limits.
        """
        n = self.steps
        a, b = cp.discretise(*cp.linearise(np.zeros(4)), STEP)
        q, r = cost_matrices(self.tolerances)
        # The cost of everything after the plan ends, as if LQR took over from there.
        after = solve_discrete_are(a, b[:, None], q, np.array([[r]]))

        to_units = np.diag(UNITS)
        a = a * UNITS / UNITS[:, None]
        b = b * FORCE_UNIT / UNITS
        q, after, r = to_units @ q @ to_units, to_units @ after @ to_units, r * FORCE_UNIT**2

        states, forces, excess = 4 * (n + 1), n, 2 * n
        self._size = states + forces + excess
        cost = sparse.block_diag(
            [
                sparse.kron(sparse.eye(n), q),
                after,
                r * sparse.eye(n),
                EXCESS_SQUARED * sparse.eye(excess),
            ]
        )
        linear = np.concatenate([np.zeros(states + forces), np.full(excess, EXCESS)])

        # Rows 1: the plan starts at the measured state and then obeys the model.
        moves = sparse.kron(sparse.eye(n + 1), -sparse.eye(4)) + sparse.kron(
            sparse.diags([np.ones(n)], [-1]), a
        )
        pushes = sparse.kron(sparse.vstack([sparse.csc_matrix((1, n)), sparse.eye(n)]), b[:, None])
        # Rows 2 and 3: position and lean, less the excess, stay within the limit on each side.
        seen = sparse.hstack(
            [sparse.csc_matrix((excess, 4)), sparse.kron(sparse.eye(n), np.eye(2, 4))]
        )
        none = sparse.csc_matrix((excess, forces))
        rows = sparse.bmat(
            [
                [moves, pushes, None],
                [seen, none, -sparse.eye(excess)],
                [seen, none, sparse.eye(excess)],
                [None, sparse.eye(forces), None],
                [None, None, sparse.eye(excess)],
            ],
            format="csc",
        )
        edge = np.tile([self.limits.position, np.radians(self.limits.lean)] / UNITS[:2], n)
        push = np.full(forces, min(self.limits.force, cp.MAX_FORCE) / FORCE_UNIT)
        free = np.full(excess, np.inf)
        self._low = np.concatenate([np.zeros(states), -free, -edge, -push, np.zeros(excess)])
        self._high = np.concatenate([np.zeros(states), edge, free, push, free])
        self._solver = osqp.OSQP()
        self._solver.setup(
            sparse.triu(cost, format="csc"), linear, rows, self._low, self._high,
            verbose=False, max_iter=500,  # so that a hard plan cannot take much longer than usual
        )  # fmt: skip

    def plan(self, state) -> tuple[np.ndarray, np.ndarray]:
        """The states and forces of the best plan from this state."""
        self._low[:4] = self._high[:4] = -np.asarray(state) / UNITS
        self._solver.update(l=self._low, u=self._high)
        self.answer = self._solver.solve(raise_error=False)
        states = self.answer.x[: 4 * (self.steps + 1)].reshape(-1, 4) * UNITS
        forces = self.answer.x[states.size :][: self.steps] * FORCE_UNIT
        return states, forces

    def force(self, x: float, theta: float) -> float:
        """The force to apply until the next step, from the latest measurements."""
        state = self._speeds.state(x, theta)
        if abs(cp.wrap(theta)) > GIVE_UP:
            return 0.0
        _, forces = self.plan(state)
        return float(np.clip(forces[0], -self.limits.force, self.limits.force))

