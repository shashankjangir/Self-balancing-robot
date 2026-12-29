"""Trajectory optimisation for any Plant, and following the result.

The idea is that of cart pendulum lesson 5: cut the motion into pieces, and choose every state
and input at once so that each piece obeys the equations of motion. This version solves it as a
row of quadratic programs, each with the equations linearised about the answer before it. That
stays quick for larger systems.
"""

import numpy as np
from scipy import sparse
from scipy.interpolate import CubicHermiteSpline
from scipy.sparse.linalg import splu

from control import Law, best_gains, cost_matrices, discretise


def gaps(plant, states, inputs, step):
    """How far each piece is from obeying the equations of motion. All zero for a real motion."""
    slopes = plant.derivatives(states, inputs)
    return states[:, 1:] - states[:, :-1] - step / 2 * (slopes[:, 1:] + slopes[:, :-1])


def _solve_qp(hessian, slope, rows, wanted, lower, upper):
    """Minimises x @ hessian @ x / 2 + slope @ x, with rows @ x = wanted and lower <= x <= upper.

    A primal-dual interior-point method: it stays inside the bounds and closes in on them. It
    needs about 20 rounds however badly scaled the numbers are, where OSQP can need 100,000.
    """
    x = np.where(np.isfinite(lower) & np.isfinite(upper), (lower + upper) / 2, 0.0)
    x = np.where(np.isfinite(lower) & ~np.isfinite(upper), lower + 1, x)
    x = np.where(~np.isfinite(lower) & np.isfinite(upper), upper - 1, x)
    free = upper - lower > 1e-10  # the others cannot move: leave them out
    wanted, slope = wanted - rows[:, ~free] @ x[~free], (slope + hessian @ (x * ~free))[free]
    hessian, rows, low, high = hessian[free][:, free], rows[:, free], lower[free], upper[free]
    answer, x = x, x[free]
    under, over = np.isfinite(low), np.isfinite(high)
    pull_low, pull_high = under * 1.0, over * 1.0  # the bounds' multipliers
    price = np.zeros(len(wanted))
    count = under.sum() + over.sum()
    for _ in range(60):
        above = np.where(under, x - low, 1.0)
        below = np.where(over, high - x, 1.0)
        tight = (pull_low @ above + pull_high @ below) / count
        uphill = hessian @ x + slope - rows.T @ price - pull_low + pull_high
        off = rows @ x - wanted
        if tight < 1e-9 and np.abs(uphill).max() < 1e-7 and np.abs(off).max() < 1e-9:
            break
        stiff = sparse.diags(pull_low / above + pull_high / below + 1e-10)
        system = sparse.bmat([[hessian + stiff, rows.T], [rows, -1e-11 * sparse.eye(len(off))]], "csc")
        solve = splu(system).solve

        def move(aim_low, aim_high):
            """Newton's step towards multiplier x distance = aim, for every bound."""
            right = -uphill + aim_low / above - pull_low - aim_high / below + pull_high
            step = solve(np.concatenate([right, -off]))
            dx, dprice = step[: len(x)], -step[len(x) :]
            dlow = aim_low / above - pull_low - pull_low / above * dx
            dhigh = aim_high / below - pull_high + pull_high / below * dx
            return dx, dprice, dlow * under, dhigh * over

        def furthest(dx, dlow, dhigh):
            """The share of a step that keeps every distance and multiplier above zero."""
            now = np.concatenate([above[under], below[over], pull_low[under], pull_high[over]])
            change = np.concatenate([dx[under], -dx[over], dlow[under], dhigh[over]])
            down = change < 0
            return min(1.0, 0.995 * np.min(-now[down] / change[down], initial=np.inf))

        # Mehrotra's rule: try going all the way, and see how far that gets.
        dx, _, dlow, dhigh = move(0 * x, 0 * x)
        part = furthest(dx, dlow, dhigh)
        left = (pull_low + part * dlow) @ (above + part * dx * under)
        left += (pull_high + part * dhigh) @ (below - part * dx * over)
        aim = tight * (left / count / tight) ** 3
        dx, dprice, dlow, dhigh = move(under * (aim - dx * dlow), over * (aim + dx * dhigh))
        part = furthest(dx, dlow, dhigh)
        x, price = x + part * dx, price + part * dprice
        pull_low, pull_high = pull_low + part * dlow, pull_high + part * dhigh
    answer[free] = x
    return answer


def optimise(
    plant, start, end, duration, pieces, input_limits, state_limits=None, guess=None,
    rounds=200, smooth=0.0,
):  # fmt: skip
    """The gentlest motion near a first guess. Returns times (k,), states (n, k), inputs (m, k).

    smooth  the price of changing the inputs quickly
    Raises RuntimeError if no motion that obeys the rules is found.
    """
    n, m, points, step = len(start), len(plant.limits), pieces + 1, duration / pieces
    size = n + m  # the unknowns are ordered point by point: its state, then its inputs
    if guess is None:
        guess = np.linspace(start, end, points).T, np.zeros((m, points))
    z = np.concatenate(guess).T.ravel()
    units = np.where(np.isfinite(plant.tolerances), plant.tolerances, 1.0)
    units = np.concatenate([np.maximum(units, 0.05), plant.input_tolerances])
    scale = np.tile(units, points)

    price = np.zeros(size)
    price[n:] = step / np.asarray(plant.input_tolerances) ** 2
    change = sparse.diags([-np.ones(pieces), np.ones(pieces)], [0, 1], shape=(pieces, points))
    cost = 2 * sparse.kron(sparse.eye(points), np.diag(price)) + 2 * smooth * sparse.kron(
        change.T @ change, np.diag(price > 0)
    )
    low = np.full((points, size), -np.inf)
    for i, limit in (state_limits or {}).items():
        low[:, i] = -limit
    low[:, n:] = -np.asarray(input_limits)
    high = -low
    low[0, :n] = high[0, :n] = start
    low[-1, :n] = high[-1, :n] = end
    low, high = low.ravel(), high.ravel()

    def split(z):
        table = z.reshape(points, size).T
        return table[:n], table[n:]

    def broken(z):
        """How badly the rules are broken in total."""
        outside = np.maximum(0, low - z) + np.maximum(0, z - high)
        return np.abs(gaps(plant, *split(z), step)).sum() + outside.sum()

    def score(z, weight):
        return z @ (cost @ z) / 2 + weight * broken(z)

    weight, reach = 10.0, 1.0  # price of a broken rule; how far one round may move, in units
    for _ in range(rounds):
        states, inputs = split(z)
        a, b = plant.linearise(states, inputs)
        ab = np.concatenate([a, b], axis=1)  # (n, size, points)
        here = np.concatenate([np.eye(n), np.zeros((n, m))], axis=1)[:, :, None]
        left = (-here - step / 2 * ab[:, :, :-1]).transpose(2, 0, 1)
        right = (here - step / 2 * ab[:, :, 1:]).transpose(2, 0, 1)
        k = np.arange(pieces)
        rows = sparse.bsr_matrix(
            (np.stack([left, right], 1).reshape(-1, n, size), np.stack([k, k + 1], 1).ravel(), 2 * np.arange(points)),
            shape=(n * pieces, size * points),
        )  # fmt: skip
        gap = gaps(plant, states, inputs, step).T.ravel()

        # Solve for the change, in units. `slack` lets a rule stay broken, at a price, so that
        # every round has an answer.
        count = n * pieces
        eye = sparse.eye(count)
        problem = sparse.hstack([rows @ sparse.diags(scale), eye, -eye], "csr")
        hessian = sparse.diags(scale) @ cost @ sparse.diags(scale) + 1e-6 * sparse.eye(size * points)
        hessian = sparse.block_diag([hessian, sparse.csr_matrix((2 * count, 2 * count))], "csr")
        slope = np.concatenate([scale * (cost @ z), np.full(2 * count, weight)])
        lower, upper = np.maximum((low - z) / scale, -reach), np.minimum((high - z) / scale, reach)
        shut = lower > upper  # further outside than one round can move
        lower[shut] = upper[shut] = np.clip(lower[shut], -reach, reach)
        lower = np.concatenate([lower, np.zeros(2 * count)])
        upper = np.concatenate([upper, np.full(2 * count, np.inf)])
        found = _solve_qp(hessian, slope, problem, -gap, lower, upper)
        if not np.isfinite(found).all():
            reach /= 4
            continue
        move = scale * found[: len(z)]
        new = z + move
        promised = (new @ (cost @ new) / 2) + weight * np.abs(rows @ move + gap).sum()
        old, now = score(z, weight), score(new, weight)
        if now > old - 0.7 * (old - promised):
            # The equations curve away from the straight lines of this round. Aim off by as much
            # as they were seen to, and try once more.
            curved = gaps(plant, *split(new), step).T.ravel() - rows @ move
            again = z + scale * _solve_qp(hessian, slope, problem, -curved, lower, upper)[: len(z)]
            if score(again, weight) < now:
                new, now = again, score(again, weight)
        ratio = (old - now) / max(old - promised, 1e-12)
        if old - promised < 1e-7 * (1 + abs(old)):
            if broken(z) < 1e-4 * points:
                break
            weight *= 4
            reach = max(reach, 0.5)
            continue
        if ratio > 0.1:
            z = new
        reach = min(reach * 2, 20.0) if ratio > 0.7 else reach / 3 if ratio < 0.25 else reach
        if reach < 1e-6:
            break
    if broken(z) > 1e-3 * points:
        raise RuntimeError(f"No motion found: the rules are still broken by {broken(z):.3g}")
    return np.linspace(0, duration, points), *split(z)


def save(path, plant, times, states, inputs):
    header = ",".join(["time_s", *plant.states, *(f"input_{i + 1}" for i in range(len(inputs)))])
    table = np.column_stack([times, states.T, inputs.T])
    np.savetxt(path, table, "%.6f", ",", header=header, comments="")


def load(path, plant):
    table = np.loadtxt(path, delimiter=",", skiprows=1)
    n = 1 + len(plant.states)
    return table[:, 0], table[:, 1:n].T, table[:, n:].T


class Follow(Law):
    """Follows a saved motion, correcting any drift with gains worked out all along it.

    before  a law that brings the system to the start of the motion, and how close it must be
    after   a law that holds the end
    """

    feedback = True  # switched off in the lessons, to show what happens without it

    def __init__(self, plant, motion, before, after, near, lost):
        times, states, inputs = motion
        self.plant, self.before, self.after = plant, before, after
        self.near, self.lost = np.asarray(near), lost  # lost: {number in the state: error}
        self.times = np.arange(0, times[-1], plant.period)
        spline = CubicHermiteSpline(times, states.T, plant.derivatives(states, inputs).T)
        self.states = spline(self.times)
        self.inputs = np.array([np.interp(self.times, times, row) for row in inputs]).T
        self.start, self.end = states[:, 0], states[:, -1]
        self.gains = self._gains_along_the_motion()
        self.reset()

    def _gains_along_the_motion(self):
        plant = self.plant
        q, r = cost_matrices(plant.tolerances, plant.input_tolerances)
        a, b = plant.linearise(self.states.T, self.inputs.T)
        _, p = best_gains(*discretise(*plant.linearise(self.end), plant.period), q, r)
        gains = np.zeros((len(self.times), len(plant.limits), len(plant.states)))
        for k in reversed(range(len(self.times))):  # each best step depends on what comes after
            ad, bd = discretise(a[:, :, k], b[:, :, k], plant.period)
            gains[k] = np.linalg.solve(r + bd.T @ p @ bd, bd.T @ p @ ad)
            p = q + ad.T @ p @ (ad - bd @ gains[k])
        return gains

    def reset(self) -> None:
        self.stage, self._step = "before", 0
        self.before.reset()
        self.after.reset()

    def push(self, state, goal):
        wrap = self.plant.wrap
        if self.stage == "before" and np.all(np.abs(wrap(state - self.start - goal)) <= self.near):
            self.stage, self._step = "motion", 0
        if self.stage == "motion":
            if self._step >= len(self.times):
                self.stage = "after"
            else:
                k = self._step
                self._step += 1
                error = wrap(state - self.states[k] - goal)
                if self.feedback and self._lost(error):
                    self.stage = "before"
                    self.before.reset()
                else:
                    return self.inputs[k] - (self.gains[k] @ error if self.feedback else 0)
        if self.stage == "after":
            if self._lost(wrap(state - self.end - goal)):
                self.stage = "before"
                self.before.reset()
            else:
                return self.after.push(state, goal + self.end)
        return self.before.push(state, goal + self.start)

    def _lost(self, error):
        return any(abs(error[i]) > limit for i, limit in self.lost.items())
