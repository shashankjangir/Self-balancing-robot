"""Checks the shared methods on a small made-up system, a stick balanced by a motor.

It is none of the five systems, so training it here leaves their training to the dashboard.
"""

import numpy as np
import pytest

import planning
from control import Controller, Differences, KalmanFilter, Lqr, Mpc
from learning import Learned, Network, Policy, Trainer, saved_score, train
from plant import Plant, settled_after, simulate


class Stick(Plant):
    states = ("angle_rad", "angle_dot_rad_s")
    angles = (0,)
    limits = np.array([2.0])
    seen = np.array([[1.0, 0.0]])
    noise = np.array([0.01])
    rates = {1: 0}
    tolerances = np.array([0.1, np.inf])
    input_tolerances = np.array([1.0])
    state_limits = {0: 0.5}
    unknown_push = np.array([0.1])
    fail_at = {0: 0.8}

    class Params:
        pass

    def xml(self):
        return """<mujoco><option timestep="0.001" integrator="RK4"/><worldbody><body>
            <joint name="j" axis="0 1 0"/><inertial pos="0 0 0.5" mass="0.4" diaginertia="0.1 0.1 0.1"/>
            </body></worldbody><actuator><motor joint="j"/></actuator></mujoco>"""

    def derivatives(self, state, inputs):
        return np.stack([state[1], (0.4 * 9.81 * 0.5 * np.sin(state[0]) + inputs[0]) / 0.2])

    def read(self, model, data):
        return np.concatenate([data.qpos, data.qvel])

    def write(self, model, data, state):
        data.qpos[:], data.qvel[:] = state[:1], state[1:]

    def start_states(self, task, count, rng):
        return rng.uniform(-0.3, 0.3, (2, count))


@pytest.fixture
def stick():
    return Stick()


def test_linearise_takes_one_or_many_states(stick):
    a, b = stick.linearise()
    np.testing.assert_allclose(a, [[0, 1], [9.81, 0]], atol=1e-6)
    np.testing.assert_allclose(b, [[0], [5]], atol=1e-6)
    many, _ = stick.linearise(np.array([[0, np.pi], [0, 0]]), np.zeros((1, 2)))
    np.testing.assert_allclose(many[1, 0], [9.81, -9.81], atol=1e-6)


@pytest.mark.parametrize("law", [Lqr, Mpc])
@pytest.mark.parametrize("estimator, noise", [(Differences, 0), (KalmanFilter, 1)])
def test_laws_balance(stick, law, estimator, noise):
    controller = Controller(stick, law(stick), estimator(stick))
    times, states, _ = simulate(stick, controller, [0.3, 0], 4, noise=noise)
    assert settled_after(times, states, {0: 0.1}) < 2


def test_mpc_is_like_lqr_away_from_limits_and_keeps_them(stick):
    state, goal = np.array([0.02, 0.0]), np.zeros(2)
    np.testing.assert_allclose(Mpc(stick).push(state, goal), Lqr(stick).push(state, goal), rtol=0.25)
    limited = Mpc(stick, input_limits=[1.2])
    assert abs(limited.push(np.array([0.3, 0.0]), goal)[0]) <= 1.2


def test_filter_finds_the_speed(stick):
    controller = Controller(stick, Lqr(stick), KalmanFilter(stick))
    _, states, _ = simulate(stick, controller, [0.3, 0], 2, noise=1)
    assert abs(controller.state[1] - states[-1, 1]) < 0.1


def test_plan_obeys_the_equations_and_can_be_followed(stick):
    hanging, upright = np.array([np.pi, 0]), np.zeros(2)
    motion = planning.optimise(stick, hanging, upright, 3.0, 60, [1.5])
    times, states, inputs = motion
    assert np.abs(planning.gaps(stick, states, inputs, times[1])).max() < 1e-3
    assert np.abs(inputs).max() < 1.5 + 1e-3
    law = planning.Follow(stick, motion, Lqr(stick), Lqr(stick), [0.1, 0.1], {0: 1.0})
    times, states, _ = simulate(stick, Controller(stick, law), hanging, 6)
    assert settled_after(times, stick.wrap(states.T).T, {0: 0.02}) < 4


def test_network_slopes_are_right():
    rng = np.random.default_rng(0)
    network = Network([3, 8, 8, 2], rng)
    network.weights = [w.astype(float) for w in network.weights]
    x, pull = rng.standard_normal((5, 3)), rng.standard_normal((5, 2))
    network(x)
    slopes = network.slopes(pull)
    for weight, slope in zip(network.weights, slopes):
        spot = tuple(0 for _ in weight.shape)
        old = weight[spot]
        found = []
        for nudge in (1e-6, -1e-6):
            weight[spot] = old + nudge
            found.append((network(x) * pull).sum())
        weight[spot] = old
        assert slope[spot] == pytest.approx((found[0] - found[1]) / 2e-6, rel=1e-4, abs=1e-7)


def test_learning_balances_the_stick(stick, tmp_path):
    trainer = Trainer(stick, "balance")
    before, _ = trainer.test()
    for _ in range(40):
        trainer.round()
    after, _ = trainer.test()
    assert before < 0.5 and after > 0.95
    trainer.policy().save(tmp_path / "policy.npz")
    law = Learned(stick, Policy.load(stick, tmp_path / "policy.npz"))
    _, states, _ = simulate(stick, Controller(stick, law), [0.2, 0], 5)
    assert np.abs(states[-1000:, 0]).max() < 0.3


def test_a_worse_run_does_not_replace_a_saved_policy(stick, tmp_path):
    path = tmp_path / "policy.npz"
    assert saved_score(stick, path) == -1
    Trainer(stick, "balance").policy().save(path, survived=1.0, reward=1.0)
    before = path.read_bytes()
    train(stick, "balance", path, minutes=0.001, report=lambda _: None)
    assert path.read_bytes() == before
    path.unlink()
    train(stick, "balance", path, minutes=0.001, report=lambda _: None)
    assert saved_score(stick, path) >= 0
