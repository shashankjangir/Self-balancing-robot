import shutil
import sys
from pathlib import Path

import mujoco
import numpy as np
import pytest

import cpp_controller as cpp  # first: it adds common/ to the path
import planning
from control import Controller, KalmanFilter, Lqr, Mpc
from plant import simulate
from robot_trials import HOLD, PERFECT, PITCH_ERROR, REAL, ROBOT, leaning, push, roll, stand, stood
from two_wheel_robot import (
    PLAN, RADIUS, Complementary, Params, Pid, TwoWheelRobot, planned_move,
)  # fmt: skip

needs_compiler = pytest.mark.skipif(not shutil.which("g++"), reason="g++ is not installed")


def accelerations(plant, state, inputs):
    """MuJoCo's own masses and forces, with the floor replaced by an exact no-slip rule."""
    model, data = plant.load(), None
    model.opt.disableflags |= mujoco.mjtDisableBit.mjDSBL_CONTACT
    data = mujoco.MjData(model)
    plant.apply(data, inputs)

    def velocity(state):
        plant.write(model, data, state)
        return data.qvel.copy()

    # qvel = allowed @ [speed, pitch rate, yaw rate], and how `allowed` changes with time.
    def allowed(state):
        return np.column_stack([velocity([*state[:3], *row]) for row in np.eye(3)])

    after = np.array(state, dtype=float)
    after[:3] += 1e-6 * after[3:]
    drift = (allowed(after) - allowed(state)) / 1e-6 @ state[3:]
    g = allowed(state)
    velocity(state)
    mujoco.mj_forward(model, data)
    mass = np.zeros((model.nv, model.nv))
    mujoco.mj_fullM(model, data, mass)
    force = data.qfrc_actuator + data.qfrc_passive - data.qfrc_bias
    return np.linalg.solve(g.T @ mass @ g, g.T @ (force - mass @ drift))


@pytest.mark.parametrize("params", [Params(), Params(body_mass=1.4, com_height=0.05, gear=34)])
def test_equations_match_mujoco(params):
    plant, rng = TwoWheelRobot(params), np.random.default_rng(0)
    for _ in range(100):
        state = rng.uniform(-1, 1, 6) * [1, 1.5, 3, 0.4, 6, 0]
        inputs = rng.uniform(-1, 1, 2) * [9, 0]
        np.testing.assert_allclose(
            plant.derivatives(state, inputs)[3:], accelerations(plant, state, inputs), atol=1e-4
        )
        # Turning on the spot while upright.
        state, inputs = np.array([0, 0, state[2], 0, 0, state[4] / 4]), np.array([0, inputs[0] / 4])
        np.testing.assert_allclose(
            plant.derivatives(state, inputs)[3:], accelerations(plant, state, inputs), atol=1e-4
        )


def test_rolling_on_a_real_floor_matches_too():
    class Nothing(Lqr):
        def push(self, state, goal):
            return np.zeros(2)

    times, states, _ = simulate(ROBOT, Controller(ROBOT, Nothing(ROBOT)), leaning(1), 0.5)
    state = np.array(leaning(1))
    for _ in range(500):
        state = ROBOT.step(state, np.zeros(2), 0.001)
    assert np.degrees(state[1]) > 10
    np.testing.assert_allclose(states[-1], state, atol=0.01)


def test_write_then_read():
    model = ROBOT.load()
    data = mujoco.MjData(model)
    state = np.array([0.3, 0.4, 0.6, 0.1, -0.5, 0.7])
    ROBOT.write(model, data, state)
    mujoco.mj_forward(model, data)
    np.testing.assert_allclose(ROBOT.read(model, data), state, atol=1e-9)
    assert model.body_subtreemass[1] == pytest.approx(1.0)


def test_motor_has_the_makers_stall_torque_and_speed():
    p = Params()
    assert 12 * p.torque_per_volt == pytest.approx(0.628, abs=0.001)
    assert 12 * p.torque_per_volt / p.torque_per_speed * 60 / (2 * np.pi) == pytest.approx(170)


def test_accelerometer_is_fooled_by_acceleration():
    model = ROBOT.load()
    data = mujoco.MjData(model)
    ROBOT.apply(data, [5, 0])
    mujoco.mj_step(model, data)
    assert abs(np.degrees(ROBOT.measure(model, data)[2])) > 10
    assert abs(np.degrees(PERFECT.measure(model, data)[2])) < 0.1


@pytest.mark.parametrize("law", [Pid, Lqr, Mpc])
def test_targets_with_real_sensors(law):
    lean, rolled, error = stand(Controller(ROBOT, law(ROBOT), KalmanFilter(ROBOT)), 12, **REAL)  # 30 s in the lessons
    assert lean < 30 and rolled <= HOLD and error <= PITCH_ERROR


def test_plan_obeys_the_equations_and_is_followed():
    times, states, inputs = planning.load(PLAN, ROBOT)
    assert np.abs(planning.gaps(ROBOT, states, inputs, times[1])).max() < 1e-3
    assert states[0, -1] == pytest.approx(1)
    _, states, _ = simulate(ROBOT, Controller(ROBOT, planned_move(ROBOT)), leaning(0), 7, world=PERFECT)
    assert stood(states) and np.abs(states[-1000:, 0] - 1).max() < 0.02


def test_lqr_falls_when_asked_for_a_metre_but_mpc_does_not():
    """The motor's top speed is the limit. MPC knows about it and LQR does not."""
    for law, survives in ((Lqr, False), (Mpc, True)):
        _, states, _ = roll(Controller(ROBOT, law(ROBOT)), 1.0, 7, world=PERFECT)
        assert stood(states) == survives


# The C++ controller.


@pytest.fixture
def robot():
    return cpp.CppController(ROBOT)


@needs_compiler
def test_cpp_meets_the_targets(robot):
    lean, rolled, error = stand(robot, **REAL)
    assert robot.status == "Armed"
    assert lean < 30 and rolled <= HOLD and error <= PITCH_ERROR


@needs_compiler
def test_cpp_gives_the_same_volts_as_the_python_version(robot):
    python = Controller(ROBOT, Pid(ROBOT), Complementary(ROBOT))
    rng = np.random.default_rng(0)
    goal = np.array([0.02, 0, 0.2, 0, 0, 0])
    robot.act(np.zeros(5), goal)  # C++ arms on this step
    python.estimator.update(np.zeros(5), None)
    for _ in range(500):
        measured = 0.001 * rng.standard_normal(5)
        np.testing.assert_allclose(robot.act(measured, goal), python.act(measured, goal), atol=2e-3)


@needs_compiler
def test_cpp_cuts_off_past_30_degrees_and_stays_off(robot):
    _, states, inputs = simulate(ROBOT, robot, leaning(0), 5, disturb=push(1.5), **REAL)
    assert robot.status == "Fault: leaned past 30°"
    # The controller goes by its own estimate, which lags the truth in a hard fall.
    off = np.flatnonzero(np.abs(states[:, 1]) > np.radians(45))[0]
    assert np.all(inputs[off:] == 0)
    for _ in range(300):
        assert not robot.act(np.zeros(5)).any()  # upright again, but it must be armed by hand


@needs_compiler
def test_cpp_cuts_off_after_12_ms_without_imu(robot):
    for _ in range(10):
        robot.act(np.full(5, 0.01))
    robot.imu_works = False
    assert [bool(robot.act(np.full(5, 0.01)).any()) for _ in range(4)] == [True, True, False, False]
    assert "12 ms" in robot.status


@needs_compiler
@pytest.mark.parametrize("bad", [np.nan, np.inf])
@pytest.mark.parametrize("sensor", [1, 3, 4])
def test_cpp_cuts_off_on_a_number_that_is_not_finite(robot, bad, sensor):
    robot.act(np.zeros(5))
    robot.act(np.zeros(5))
    measured = np.zeros(5)
    measured[sensor] = bad
    assert not robot.act(measured).any()
    assert "not finite" in robot.status
    assert np.isfinite(robot.state).all()


@needs_compiler
def test_cpp_turning_never_takes_volts_from_balancing(robot):
    robot.act(np.zeros(5))
    for _ in range(5):
        volts = robot.act(np.array([0, 0, 0, 1.5, 0.0]), np.array([0, 0, 2.0, 0, 0, 0]))
    assert volts[0] == pytest.approx(7.4, abs=0.01) and abs(volts[1]) < 0.01


@needs_compiler
def test_cpp_arming_rules():
    library, out, sensors = cpp.load(), cpp.Output(), cpp.Sensors()
    memory = cpp.ctypes.create_string_buffer(library.balance_size())
    library.balance_init(memory, np.radians(5), 1_000_000)  # as on the robot
    began = 2**32 - 500_000  # the clock wraps round half a second in

    def run(first, last, lean=0.0):
        for k in range(first, last):
            sensors.now_us = sensors.imu_us = (began + 4000 * k) % 2**32
            sensors.accel_forward, sensors.accel_up = -np.sin(lean), np.cos(lean)
            library.balance_step(memory, sensors, out)

    assert not library.balance_arm(memory)  # no data yet
    run(0, 200)
    assert not library.balance_arm(memory)  # upright, but only for 0.8 s
    run(200, 260)
    assert library.balance_arm(memory)
    run(260, 1500, lean=1.0)
    assert (out.state, out.fault) == (2, 1)
    run(1500, 5000)
    assert not library.balance_arm(memory)  # the fault must be cleared first
    library.balance_clear_fault(memory)
    assert library.balance_arm(memory)


def test_missing_compiler_gives_a_readable_message(monkeypatch, tmp_path):
    monkeypatch.setattr(cpp, "SOURCE", tmp_path)
    monkeypatch.setattr(cpp.shutil, "which", lambda _: None)
    with pytest.raises(ValueError, match="g\\+\\+ compiler, which was not found"):
        cpp.build()


# The dashboard.


@pytest.fixture
def view():
    sys.path.append(str(Path(__file__).parents[2] / "dashboard"))
    from view_two_wheel_robot import View

    return View()


def drive(view, controller, seconds):
    rng = np.random.default_rng(0)
    for step in range(round(seconds / 0.001)):
        if step % 4 == 0:
            view.apply(view.control(controller, rng))
        mujoco.mj_step(view.model, view.data)


def test_every_controller_balances_on_the_dashboard(view):
    view.noise["level"] = 1.0
    for described in view.controllers:
        if described.id.startswith("learned") or (described.id == "cpp" and not shutil.which("g++")):
            continue
        mujoco.mj_resetData(view.model, view.data)
        view.set_state({c.id: c.default for c in view.start})
        mujoco.mj_forward(view.model, view.data)
        controller = view.make_controller(described.id)
        for setting in described.settings:
            view.change_setting(controller, setting.id, setting.default)
        drive(view, controller, 3)
        assert abs(view.read()["pitch"]) < 6, described.id
        view.mode(controller)


def test_view_parameters_keys_and_poses(view):
    for param in view.params:
        view.set_param(param.id, param.min)
        view.set_param(param.id, param.default)
    view.set_state({"pitch": 0, "heading": 90, "speed": 0, "pitch_rate": 0})
    assert view.read()["heading"] == pytest.approx(90)
    view.data.qpos[:3] = 0.5, 0.2, 0.4  # lifted by hand
    view.after_pose()
    mujoco.mj_forward(view.model, view.data)
    np.testing.assert_allclose(view.data.body("body").xpos, [0.5, 0.2, RADIUS], atol=1e-9)
    view.apply(view.drive_inputs({"forward": 0, "turn": 1}))  # right: the left wheel leads
    assert view.data.ctrl[0] > 0 > view.data.ctrl[1]


@needs_compiler
def test_unplugging_the_imu_stops_the_cpp_controller(view):
    controller = view.make_controller("cpp")
    view.set_state({"pitch": 1, "heading": 0, "speed": 0, "pitch_rate": 0})
    mujoco.mj_forward(view.model, view.data)
    drive(view, controller, 1)
    assert view.mode(controller) == "Armed"
    view.noise["imu_off"] = 1.0
    drive(view, controller, 0.1)
    assert "Fault" in view.mode(controller) and not view.data.ctrl.any()
