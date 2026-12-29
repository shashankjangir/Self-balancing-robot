# Two-wheel robot, lesson 1: the model

This is the robot we want to build. It is a cart pendulum with the cart shrunk down to two wheels, and with real motors.

![The robot falling with the motors off](../systems/two_wheel_robot/results/lesson1_fall.gif)

Everything here is simulated. The parts come from the [requirements document](../research/self-balancing-robot-requirements.md).

## What is new

In the [cart pendulum](cart-pendulum-1-model.md) we could ask for any force up to 10 N. Here there are three new things:

1. **The motor sits on the body.** When it turns the wheels forwards, it turns the body backwards just as hard.
2. **We choose volts, not force.** The torque that comes out depends on how fast the wheel already turns.
3. **There are two wheels**, so the robot can also turn.

## The robot

| Symbol | Meaning | Value |
|---|---|---|
| $m_b$ | Body mass, with battery and motors | 0.9 kg |
| $m_w$ | One wheel | 0.05 kg |
| $l$ | Axle to the body's centre of mass | 0.08 m |
| $r$ | Wheel radius | 0.035 m |
| $d$ | Distance between the wheels | 0.16 m |
| $I_b$ | Body's inertia, leaning, about its centre of mass | 0.0023 kg m² |
| $I_w$ | One wheel's inertia | 0.000031 kg m² |
| $J$ | One motor's rotor, seen through the gearbox | 0.0011 kg m² |

The masses and sizes are choices, not measurements. They must be checked when the robot is built.

Six numbers describe the state: distance rolled $x$, lean (pitch) $\theta$, heading (yaw) $\psi$, and how fast each is changing.

## The motor

The reference motor is Pololu #4865. At 12 V it gives 0.628 N·m when held still (**stall**) and turns at 170 rpm with nothing to push (**no load**). In between, we use a straight line:

$$\tau = k V - e\,\omega$$

$V$ is the voltage and $\omega$ is how fast the wheel turns *as seen from the body*. The second part is **back EMF**. A turning motor is also a generator, and the voltage it makes works against yours. The faster it goes, the less it can push. At no-load speed it cannot push at all.

![The motor and its back EMF](../systems/two_wheel_robot/results/diagram_motor.svg)

| Motor at | Stall torque | Free speed | Robot's top speed |
|---|---|---|---|
| 12 V (rated) | 0.628 N·m | 170 rpm | 0.62 m/s |
| 8.4 V (full battery) | 0.439 N·m | 119 rpm | 0.44 m/s |
| 7.4 V (nominal) | 0.387 N·m | 105 rpm | 0.38 m/s |
| 6.6 V (low battery) | 0.345 N·m | 93 rpm | 0.34 m/s |

**That top speed matters.** The robot stays up by driving its wheels under the falling body. If the body falls faster than the wheels can go, it is lost. Lesson 8 measures how much this costs.

**The rotor.** The motor's rotor is tiny, but it spins 46.85 times for each turn of the wheel. Through a gearbox its inertia counts 46.85² times, about 2,200. We assume $5\times10^{-7}$ kg m² for the rotor, because the maker does not publish it. Even so it becomes the largest inertia in the drive. This is the least certain number in the model, so lesson 8 tries others.

## The equations of motion

First assume that the wheels roll without slipping. Then the wheel turns by $x/r$ over the ground, and by $x/r-\theta$ as seen from the body. As in the cart pendulum, write down the energies and use Lagrange's method:

$$T = \tfrac12\left(m_b+2m_w+\tfrac{2I_w}{r^2}\right)\dot x^2 + m_b l\cos\theta\,\dot x\dot\theta + \tfrac12(I_b+m_bl^2)\dot\theta^2 + J\left(\tfrac{\dot x}{r}-\dot\theta\right)^2$$

$$V = m_b g l\cos\theta$$

The last part of $T$ is the two rotors, which spin relative to the body. The result is two equations:

$$\left(m_b+2m_w+\tfrac{2(I_w+J)}{r^2}\right)\ddot x + \left(m_bl\cos\theta-\tfrac{2J}{r}\right)\ddot\theta = \frac{\tau}{r} + m_bl\sin\theta\,\dot\theta^2$$

$$\left(m_bl\cos\theta-\tfrac{2J}{r}\right)\ddot x + (I_b+m_bl^2+2J)\,\ddot\theta = m_bgl\sin\theta - \tau$$

with $\tau = 2kV - 2e(\dot x/r-\dot\theta)$ for both motors together.

What to notice:

- $\tau$ appears **twice**, with opposite signs. The motor pushes the wheels forwards and the body backwards.
- The rest is the cart pendulum. $m_bgl\sin\theta$ is still what makes it fall.

At rest, one volt gives 1.09 m/s² forwards and −11.2 rad/s² of lean. A robot leaning forwards needs positive volts.

### Turning

The controller has two inputs: forward volts $V$ and turn volts $V_t$. The left motor gets $V-V_t$ and the right one $V+V_t$. Each is then cut to what the battery has.

$$I_\psi\,\ddot\psi = \frac{d}{2r}\left(2kV_t - 2e\,\frac{d}{2r}\,\dot\psi\right)$$

$I_\psi$ is everything that turns, including the wheels and rotors. We treat turning as separate from balancing. That leaves out a small outward pull when it leans and turns at once. The simulation includes it.

## Why it falls faster than the pole

Lean grows like $e^{7.30t}$, so it doubles every 0.095 s. The cart pendulum took 0.125 s. Its pole was longer, and short things fall faster.

| From 1°, tilt passes | 10° | 30° | 85° |
|---|---|---|---|
| Time | 0.41 s | 0.56 s | 0.70 s |

## Can we trust the simulation?

MuJoCo knows nothing about these equations. It has a body, two wheels and a floor, and works out the contact and friction itself.

![MuJoCo and the equations](../systems/two_wheel_robot/results/lesson1_fall.png)

| Check | Result |
|---|---|
| Accelerations at 200 random states, with MuJoCo's own masses and forces and an exact no-slip rule in place of the floor | Match within 0.0001 |
| The same while turning on the spot | Match within 0.0001 |
| Falling from 1° to 30° on the real floor | Within 0.06 mm and 0.1° |
| Stall torque and no-load speed of the motor | Match the maker's numbers |

The small gap in the third row is the floor: the tyres sink and creep a tiny amount.

**Left out:** play in the gears, motor heating, a sagging battery, uneven floors, and delay in the electronics. Dry gearbox friction is off by default, and lesson 8 tries it.

## Try it on the dashboard

Choose **Two-wheel robot**, with no controller.

1. Press Play and watch it fall. With a controller switched on, the wheels can still push it along the floor afterwards.
2. Hold the up arrow. The body tips **backwards** as the wheels go forwards.
3. Set the lean to 0° and use the left and right arrows. It spins on the spot. Give it a small nudge with the mouse and it falls.
4. Set **Gear ratio** to 20 and drive again. It is faster, but pushes less.

## Run it yourself

```powershell
.venv\Scripts\python systems\two_wheel_robot\lessons_two_wheel_robot.py 1
```
