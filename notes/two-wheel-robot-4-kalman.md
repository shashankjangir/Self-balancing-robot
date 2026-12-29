# Two-wheel robot, lesson 4: two filters

The robot must find its lean from two cheap sensors. Each is wrong in its own way.

## The sensors

| Sensor | What it gives | What is wrong with it |
|---|---|---|
| **Accelerometer** | The direction of gravity, so the lean | Noisy. It also feels the robot's own acceleration |
| **Gyro** | How fast the lean changes | Adding it up over time drifts, because of a small constant error |
| **Encoders** | How far each wheel turned | Tiny steps. They cannot see a wheel slip |

A constant error is called **bias**. The [cart pendulum's sensors](cart-pendulum-4-kalman.md) had only random noise. Averaging removes noise, but it cannot remove bias.

**Why the accelerometer is fooled.** It cannot tell gravity from acceleration. When you brake in a car, you feel tipped forwards although the car is level. When the robot speeds up forwards, the accelerometer reports a lean backwards. The simulation works this out from the real motion, so the error is worst exactly when the robot is working hardest.

What we simulate at each step:

| Error | Random (typical) | Constant |
|---|---|---|
| Accelerometer lean | 2° | 1° |
| Gyro | 0.3°/s | 0.5°/s |
| Distance | 0.5 mm | none |
| Heading | 0.25° | none |

The constant errors are assumptions about what is left after calibrating. One simplification: the distance given to the Kalman filter already includes the body's own lean, which on the robot the code must add. The C++ controller gets the raw encoder values and does this itself.

## Filter 1: complementary

The gyro is good for short times and the accelerometer for long times. So use each where it is good:

![The complementary filter](../systems/two_wheel_robot/results/diagram_complementary.svg)

$$\hat\theta \leftarrow (\hat\theta + \text{gyro}\cdot\Delta t) + \frac{\Delta t}{T+\Delta t}\,\big(\theta_{\text{accelerometer}} - (\hat\theta + \text{gyro}\cdot\Delta t)\big)$$

Turn with the gyro, then move 0.4% of the way towards the accelerometer. Here $T$ is 1 s, roughly how long it takes to believe the accelerometer.

That is the whole filter: one line, and no model of the robot. The C++ controller uses it.

**Choosing $T$.** A gyro bias $b$ leaves an error of $b\,T$. With 0.5°/s and 1 s, that is 0.5°. A longer $T$ gives more of this error. A shorter $T$ lets the robot's own motion in.

## Filter 2: Kalman

This is the filter from the cart pendulum lesson, now with four sensors and the robot's equations. It also knows the volts, so it knows what motion to expect.

## Results

Simulated. The same LQR each time in the first three rows, 20 sets of random noise, 30 s from a 5° lean.

| Estimate from | Upright for 30 s | Holds ±0.10 m | Furthest | Static pitch error at most 2° | Worst |
|---|---|---|---|---|---|
| No filter | 0 of 20 | 0 of 20 | falls | 0 of 20 | falls |
| Complementary filter | 20 of 20 | **19 of 20** | ±0.102 m | 20 of 20 | 1.55° |
| Kalman filter | 20 of 20 | 20 of 20 | ±0.044 m | 20 of 20 | 0.27° |
| C++: PID, complementary filter | 20 of 20 | **19 of 20** | ±0.157 m | 20 of 20 | 1.55° |
| C++, held still for 1 s first | 20 of 20 | 20 of 20 | ±0.046 m | 20 of 20 | 1.55° |

**The two misses.** The complementary filter starts from a single accelerometer reading. In the worst run of the C++ controller that reading was 4.3° wrong, and the filter needs about a second to forget it. The robot rolled 0.157 m on a false lean. In the last row somebody holds the robot still for one second before it is armed, and the miss is gone. This is a good reason for the "upright for one second" rule in lesson 2.

![What the sensors and filters say](../systems/two_wheel_robot/results/lesson4_estimates.png)

At 2 s the robot is pushed. For a moment the accelerometer says −10° while the robot really leans forwards.

| During this run | Typical error |
|---|---|
| Accelerometer alone | 4.1° |
| Complementary filter | 1.96° |
| Kalman filter | 1.29° |

The Kalman filter is **worse** just after the push. It trusts its model, and the model does not know about a hand.

## A surprise about bias

| Accelerometer bias | Complementary: pitch error | Furthest | Kalman: pitch error | Furthest |
|---|---|---|---|---|
| 0° | 0.46° | ±0.031 m | 0.26° | ±0.044 m |
| 1° | 1.46° | ±0.069 m | 0.26° | ±0.035 m |
| 2° | **2.46°** | ±0.109 m | 0.27° | ±0.028 m |
| 3° | **3.46°** | ±0.149 m | 0.27° | ±0.028 m |
| 5° | **5.46°** | ±0.231 m | 0.28° | ±0.029 m |

The complementary filter passes the whole bias on, plus 0.46° from the gyro. The Kalman filter almost ignores it. We never told it about bias, so how?

It knows physics. A robot that really leaned 3° with no volts would be falling. The gyro says that it is not falling. So the filter decides that the accelerometer must be wrong.

This works only as well as the model does. On a slope, the robot would have to lean to stand still, and the same reasoning would mislead it.

## Which one for the robot

The C++ code uses the **complementary filter**. It is short, needs no model, and passes the 2° target if the accelerometer is calibrated to about 1.5° or better. The Kalman filter is the next step if that proves too hard.

## Try it on the dashboard

1. Choose **LQR**, set **Sensor noise** to 1 and switch the filter off. It falls at once.
2. Now set the noise to 0, still with no filter. It still falls, because of the accelerometer. Set **Accelerometer feels motion** to 0 and try again.
3. Choose **C++ controller** and raise **Accelerometer bias** one degree at a time, pressing Reset each time. In our runs it coped with 3° and fell from 4°. Then do the same with **LQR** and the filter on.
4. Set **Gyro bias** to 3°/s with each of them. This time LQR is the one that settles off centre, by about 15 cm.

## Run it yourself

```powershell
.venv\Scripts\python systems\two_wheel_robot\lessons_two_wheel_robot.py 4
```
