"""A double pendulum on a cart: its equations, MuJoCo model, PID attempt and swing-up.

Both angles are measured from upright, so rod 2's angle does not depend on rod 1's. MuJoCo's
second joint measures rod 2 against rod 1 instead; read() and write() convert.
"""

import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np

sys.path.append(str(Path(__file__).parents[2] / "common"))
import planning  # noqa: E402
from control import Law, Lqr, best_gains, cost_matrices, discretise  # noqa: E402
from plant import Plant  # noqa: E402

RESULTS = Path(__file__).with_name("results")
PLAN_PATH = RESULTS / "swing_up_plan.csv"
HANGING = np.array([0, np.pi, np.pi, 0, 0, 0])
RAIL = 1.5  # m from the centre to each end


@dataclass(frozen=True)
class Params:
    cart_mass: float = 0.6  # kg
    mass1: float = 0.2  # kg, the lower rod
    mass2: float = 0.15  # kg, the upper rod
    length1: float = 0.4  # m, both rods are uniform
    length2: float = 0.4  # m
    cart_damping: float = 0.1  # N s/m
    hinge_damping: float = 0.001  # N m s/rad, in each hinge
    gravity: float = 9.81  # m/s^2


class DoublePendulum(Plant):
    Params = Params
    states = ("x_m", "theta1_rad", "theta2_rad", "v_m_s", "omega1_rad_s", "omega2_rad_s")
    angles = (1, 2)
    limits = np.array([20.0])  # N

    seen = np.eye(3, 6)
    noise = np.array([0.001, np.radians(0.1), np.radians(0.1)])
    rates = {3: 0, 4: 1, 5: 2}

    tolerances = np.array([0.2, np.radians(3), np.radians(3), np.inf, np.inf, np.inf])
    input_tolerances = np.array([2.0])
    state_limits = {0: 1.35, 1: np.radians(30), 2: np.radians(30)}
    limit_price = 10.0  # at 100, MPC clings to its cart limit until the rods lean too far to catch
    unknown_push = np.array([1.0])
    fail_at = {0: RAIL, 1: np.radians(45), 2: np.radians(45)}

    tasks = {
        "balance": "Start with a small lean on both rods and stay upright",
        "swing-up": "Start hanging, swing both rods up and stay there",
    }

    def xml(self):
        p = self.params
        thin1, thin2 = p.mass1 * p.length1**2 / 12, p.mass2 * p.length2**2 / 12
        return f"""
<mujoco model="double_pendulum">
  <compiler angle="radian"/>
  <option timestep="0.001" integrator="RK4" gravity="0 0 {-p.gravity}"/>
  <visual>
    <global offwidth="960" offheight="540"/>
    <headlight ambient="0.35 0.35 0.35" diffuse="0.5 0.5 0.5"/>
  </visual>
  <asset>
    <texture name="sky" type="skybox" builtin="flat" rgb1="0.95 0.95 0.94" rgb2="0.95 0.95 0.94" width="32" height="192"/>
  </asset>
  <default><geom contype="0" conaffinity="0"/></default>
  <worldbody>
    <light castshadow="false" pos="0 -2 3" dir="0 0.5 -1"/>
    <camera name="side" pos="0 -3.2 0" xyaxes="1 0 0 0 0 1" fovy="35"/>
    <geom name="rail" type="capsule" fromto="-1.6 0 0 1.6 0 0" size="0.01" rgba="0.55 0.55 0.53 1"/>
    <geom name="stop_left" type="box" pos="-1.61 0 0" size="0.015 0.03 0.045" rgba="0.3 0.3 0.3 1"/>
    <geom name="stop_right" type="box" pos="1.61 0 0" size="0.015 0.03 0.045" rgba="0.3 0.3 0.3 1"/>
    <geom name="centre_mark" type="box" pos="0 0.03 -0.07" size="0.004 0.004 0.03" rgba="0.55 0.55 0.53 1"/>
    <body name="cart">
      <joint name="slide" type="slide" axis="1 0 0" range="{-RAIL} {RAIL}" limited="true" damping="{p.cart_damping}"/>
      <inertial pos="0 0 0" mass="{p.cart_mass}" diaginertia="0.001 0.001 0.001"/>
      <geom name="cart" type="box" size="0.09 0.04 0.035" rgba="0.122 0.435 0.816 1"/>
      <body name="rod1" pos="0 -0.055 0">
        <joint name="hinge1" type="hinge" axis="0 1 0" damping="{p.hinge_damping}"/>
        <inertial pos="0 0 {p.length1 / 2}" mass="{p.mass1}" diaginertia="{thin1} {thin1} 0.00001"/>
        <geom name="rod1" type="capsule" fromto="0 0 0 0 0 {p.length1}" size="0.011" rgba="0.851 0.329 0.118 1"/>
        <geom name="hinge1" type="cylinder" fromto="0 -0.013 0 0 0.013 0" size="0.018" rgba="0.2 0.2 0.2 1"/>
        <body name="rod2" pos="0 -0.025 {p.length1}">
          <joint name="hinge2" type="hinge" axis="0 1 0" damping="{p.hinge_damping}"/>
          <inertial pos="0 0 {p.length2 / 2}" mass="{p.mass2}" diaginertia="{thin2} {thin2} 0.00001"/>
          <geom name="rod2" type="capsule" fromto="0 0 0 0 0 {p.length2}" size="0.01" rgba="0.541 0.310 0.769 1"/>
          <geom name="hinge2" type="cylinder" fromto="0 -0.013 0 0 0.038 0" size="0.016" rgba="0.2 0.2 0.2 1"/>
        </body>
      </body>
    </body>
  </worldbody>
  <actuator>
    <motor name="cart_force" joint="slide" ctrllimited="true" ctrlrange="{-self.limits[0]} {self.limits[0]}"/>
  </actuator>
</mujoco>"""  # noqa: E501

    def derivatives(self, state, inputs):
        _, t1, t2, v, w1, w2 = state
        p = self.params
        half1, half2 = p.length1 / 2, p.length2 / 2
        h1 = p.mass1 * half1 + p.mass2 * p.length1  # the names of the note, lesson 1
        h2 = p.mass2 * half2
        h3 = p.mass2 * p.length1 * half2
        s1, s2, s12 = np.sin(t1), np.sin(t2), np.sin(t1 - t2)

        # Mass matrix @ accelerations = right-hand side. The matrix is symmetric.
        m11 = p.cart_mass + p.mass1 + p.mass2
        m12, m13, m23 = h1 * np.cos(t1), h2 * np.cos(t2), h3 * np.cos(t1 - t2)
        m22 = p.mass1 * p.length1**2 / 3 + p.mass2 * p.length1**2
        m33 = p.mass2 * p.length2**2 / 3
        between = p.hinge_damping * (w2 - w1)
        r1 = inputs[0] - p.cart_damping * v + h1 * s1 * w1**2 + h2 * s2 * w2**2
        r2 = h1 * p.gravity * s1 - h3 * s12 * w2**2 - p.hinge_damping * w1 + between
        r3 = h2 * p.gravity * s2 + h3 * s12 * w1**2 - between

        # The inverse of a symmetric 3 x 3 matrix, written out: fast for many states at once.
        c11, c12, c13 = m22 * m33 - m23**2, m13 * m23 - m12 * m33, m12 * m23 - m13 * m22
        c22, c23, c33 = m11 * m33 - m13**2, m12 * m13 - m11 * m23, m11 * m22 - m12**2
        determinant = m11 * c11 + m12 * c12 + m13 * c13
        a = (c11 * r1 + c12 * r2 + c13 * r3) / determinant
        a1 = (c12 * r1 + c22 * r2 + c23 * r3) / determinant
        a2 = (c13 * r1 + c23 * r2 + c33 * r3) / determinant
        return np.stack([v, w1, w2, a, a1, a2])

    def read(self, model, data):
        x, t1, bend = data.qpos
        v, w1, bending = data.qvel
        return np.array([x, t1, t1 + bend, v, w1, w1 + bending])

    def write(self, model, data, state):
        x, t1, t2, v, w1, w2 = state
        data.qpos[:] = x, t1, t2 - t1
        data.qvel[:] = v, w1, w2 - w1

    # Learning.

    def start_states(self, task, count, rng):
        lean, turn = np.radians(5), np.radians(10)
        spread = np.array([0.3, lean, lean, 0.1, turn, turn])
        state = spread[:, None] * rng.uniform(-1, 1, (6, count))
        if task == "swing-up":
            # Half hang, a quarter are anywhere and a quarter are nearly up, so that the end of
            # the task is practised before the policy can reach it by itself.
            kind = rng.uniform(size=count)
            state[1:3, kind < 0.5] += np.pi
            anywhere = (kind >= 0.5) & (kind < 0.75)
            state[1:3, anywhere] = rng.uniform(-np.pi, np.pi, (2, anywhere.sum()))
        return state

    def reward(self, state, inputs, task):
        if task == "balance":
            return super().reward(state, inputs, task)
        x, t1, t2, _, w1, w2 = state
        height = (p1 := (1 + np.cos(t1)) / 2) * 0.4 + 0.6 * p1 * (1 + np.cos(t2)) / 2
        still = np.exp(-(w1**2 + w2**2) / 50)
        # Mostly for height; the rest only for being up, slow and near the centre.
        return (0.6 * height + 0.4 * height**4 * still) * np.exp(-((x / 1.0) ** 2))

    def failed(self, state, task):
        if task == "balance":
            return super().failed(state, task)
        x, _, _, v, w1, w2 = np.abs(state)
        return (x > RAIL) | (v > 15) | (w1 > 50) | (w2 > 50)


@dataclass(frozen=True)
class Gains:
    """Found by tune_double_pid.py. Force = p x angle + i x its sum + d x its speed + cart terms."""

    watch: tuple[int, int]  # the angle it steers by, as (lower, upper) shares
    p: float  # N/rad
    i: float  # N/(rad s)
    d: float  # N s/rad
    cart_p: float  # N/m
    cart_d: float  # N s/m


GAINS = {
    "lower": Gains((1, 0), 23.0, -1490.0, 56.0, 2.8, 146.0),  # the best found, and not enough
    "upper": Gains((0, 1), -557.0, -1490.0, -69.0, -314.0, 11.6),
    "bend": Gains((-1, 1), -52.0, -119.0, -0.8, -0.79, -0.69),  # upper angle minus lower angle
}


class Pid(Law):
    """One PID loop on one angle, plus a PD loop on the cart."""

    def __init__(self, plant, gains):
        self.plant, self.gains = plant, gains
        self.reset()

    def reset(self):
        self._sum = 0.0

    def push(self, state, goal):
        g, error = self.gains, self.plant.wrap(state - goal)
        angle, speed = np.dot(g.watch, error[1:3]), np.dot(g.watch, error[4:])
        added = self._sum + angle * self.plant.period
        push = g.p * angle + g.i * added + g.d * speed + g.cart_p * error[0] + g.cart_d * error[3]
        if abs(push) < self.plant.limits[0]:  # stop adding up at the limit, or it "winds up"
            self._sum = added
        return np.array([push])


class Settle(Law):
    """Brings the rods to rest hanging down."""

    SPRING, DAMPER = 15.0, 4.0  # N/m and N s/m
    NEAR = np.array([np.inf, 0.5, 0.5, np.inf, 4, 4])  # within this, LQR takes over

    def __init__(self, plant):
        self.plant = plant
        tolerances = [0.2, 0.2, 0.2, 1, 2, 2]
        a, b = discretise(*plant.linearise(HANGING), plant.period)
        self.gains, _ = best_gains(a, b, *cost_matrices(tolerances, [3.0]))

    def push(self, state, goal):
        error = self.plant.wrap(state - goal)
        if np.any(np.abs(error) > self.NEAR):
            # Like a spring and a damper on the cart. A damper only ever takes energy out, so
            # this calms the rods however wildly they spin.
            return np.array([-self.SPRING * error[0] - self.DAMPER * error[3]])
        return -self.gains @ error  # LQR designed about hanging: quicker, but only right nearby


def swing_up(plant):
    """Follows the plan from hanging to upright, then balances."""
    lost = {1: np.radians(45), 2: np.radians(45)}
    near = [0.02, 0.03, 0.03, 0.05, 0.15, 0.15]
    motion = planning.load(PLAN_PATH, plant)
    return planning.Follow(plant, motion, Settle(plant), Lqr(plant), near, lost)
