# Ballbot, lesson 4: which sensors, and how to mix them

The [cart pendulum note](cart-pendulum-4-kalman.md) explains how a Kalman filter works. Here the filter gets eight states and a new kind of sensor.

## What the robot measures

| Sensor | Measures | Typical error |
|---|---|---|
| Wheel encoders | $x$ and $y$, from how far the ball was turned | 2 mm |
| Inertial sensor, lean | $\theta_x$ and $\theta_y$ | 0.5° |
| Inertial sensor, gyroscope | $\dot\theta_x$ and $\dot\theta_y$ | 1°/s |
| Nothing | $\dot x$ and $\dot y$ | - |

The **gyroscope** is new. It measures how fast the body turns, directly. On the cart we had to work out the pole's speed from differences, and that is what ruined the controllers. Here the lean rates arrive ready to use, and only the ball's speed is missing.

## One missing number is enough to fail

Without a filter, the ball's speed comes from two positions 4 ms apart. An error of 2 mm divided by 4 ms is large:

| Typical error | Position | Lean | Ball speed | Lean rate |
|---|---|---|---|---|
| Sensors and differences | 2.0 mm | 0.51° | 0.689 m/s | 1.00°/s |
| Kalman filter | 0.4 mm | 0.05° | 0.003 m/s | 0.41°/s |

LQR multiplies the speed by 9.57. An error of 0.689 m/s becomes 6.6 N m of false torque, twice what the motors have.

![Estimates compared with the truth](../systems/ballbot/results/lesson4_estimates.png)

The top plot shows the filter's strength. **No sensor measures the ball's speed, yet the estimate is good.** The model knows that the lean, the torque and the speed belong together. If the body tips a certain way, the ball must be speeding up, so the good lean sensors help to find the speed.

## The filter

It is the filter from the cart pendulum with two changes:

- **Bigger tables.** The state has 8 numbers and the measurement has 6. The equations look the same. That is the point of writing them with matrices.
- **The model is refreshed at every step.** It is linearised about the latest estimate and not only about upright. This is called an **extended Kalman filter**. It stays right at larger leans.

We tell it the sensor errors in the first table, and that unknown pushes of about 0.3 N m may act on each axis.

## Results

Simulated. Each row is 20 runs with different random noise, each leaning in a different direction.

| Controller | Noise | Recovers within 3 s | Slowest | Holds within ±0.10 m | Furthest |
|---|---|---|---|---|---|
| PID, no filter | usual | 0 of 20 | never settles | 18 of 20 | ±0.106 m |
| LQR, no filter | usual | 0 of 20 | never settles | 0 of 20 | over 1 m |
| **PID and Kalman filter** | usual | **20 of 20** | 1.04 s | **20 of 20** | ±0.040 m |
| **LQR and Kalman filter** | usual | **20 of 20** | 0.88 s | **20 of 20** | ±0.029 m |
| LQR and Kalman filter | 5 × usual | 10 of 20 | not in 4 s | not tested | not tested |

What to notice:

- **PID without a filter does not fall.** It shakes too much to stay within 1°, so it misses the recovery target in every run, but it nearly holds its place. Its gain on the ball's speed is smaller: 25 × 0.20 = 5 N m per m/s, about half of LQR's. Thanks to the gyroscope its lean loop gets clean numbers.
- **LQR without a filter falls.** Better gains on paper were worse with real sensors. The design assumed that the speed is known.
- **With the filter, five times the noise is too much.** Half of the runs miss the 3 s. The filter was not told about the extra noise, so it trusts the sensors more than it should.

What this does not show:

- The noise is random around the true value. Real gyroscopes also have a constant error, called bias. The two-wheel robot deals with that.
- Real encoders sit on the wheels. If a wheel slips on the ball, the position is wrong for good. Slipping wheels are not simulated.
- The encoders really measure the ball's turning **relative to the body**, so the lean has to be added first. We assume that is done.

## Try it on the dashboard

Under **Sensors**, set the noise to 1 × usual.

1. Run **LQR** with the Kalman filter on. Then switch the filter off and watch the torque plots.
2. Do the same with **PID**.
3. With the filter on, raise the noise step by step. When does it stop coping?
4. With the filter on, drag the robot with the mouse. The filter does not know about your hand, so it is briefly wrong.

## Run it yourself

```powershell
.venv\Scripts\python systems\ballbot\lessons_ballbot.py 4
```
