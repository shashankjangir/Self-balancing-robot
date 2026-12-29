# Cart pendulum, lesson 4: the Kalman filter

Until now the controller measured everything perfectly. Real sensors never do.

![Balancing with noisy sensors](../systems/cart_pendulum/results/lesson4_kalman.gif)

## The problem

Every measurement now gets a random error, typically 0.5° on the angle and 2 mm on the position. That sounds harmless. It breaks both controllers:

![The same noisy sensors, three controllers](../systems/cart_pendulum/results/lesson4_runs.png)

The angle is not the problem. The **speeds** are. We work out speed as the change since the last measurement, divided by 4 ms. Dividing by such a small time makes small errors huge: half a degree of noise becomes about 180°/s of false pole speed. The controller reacts to motion that is not there and slams between −10 N and +10 N.

## The idea

There are two ways to know where the pole is, and both are flawed:

| Source | Strength | Weakness |
|---|---|---|
| **The model:** where was it, and what did I push? | Smooth, and includes the speeds | Drifts, because small errors add up |
| **The sensors** | Never drift | Noisy, and do not measure speed |

A Kalman filter mixes them. At every step it does two things:

1. **Predict.** Move the last estimate forward 4 ms with the model and the force that was applied.
2. **Correct.** Compare the prediction with the measurement, and move part of the way towards it.

![Inside the Kalman filter](../systems/cart_pendulum/results/diagram_kalman_filter.svg)

In equations, with $\hat s$ for the estimate and $z$ for the measurement:

$$\text{predict:}\quad \hat s^- = A\hat s + B F \qquad\qquad \text{correct:}\quad \hat s = \hat s^- + L\,(z - C\hat s^-)$$

- $z - C\hat s^-$ is the **surprise**: what the sensors say minus what was expected. $C$ picks out the two numbers that are measured.
- $L$ is the **Kalman gain**: how much of the surprise to believe. Near 0 means "trust the model", near 1 means "trust the sensor".

### How it finds the speeds

Nothing measures the speeds, yet the filter estimates them. If the pole keeps turning up further right than predicted, the most likely reason is that it is moving faster than thought. So a surprise in the angle also corrects the speed.

### How it chooses the gain

The filter also tracks how unsure it is, in a table called the **covariance** $P$. Predicting makes it less sure, because unknown pushes may have happened. Correcting makes it more sure. The gain weighs the two:

$$L = P^- C^T \,(C P^- C^T + \mathcal{R})^{-1}$$

In words: *my uncertainty ÷ (my uncertainty + the sensor's uncertainty)*.

You supply three numbers, in [kalman.py](../systems/cart_pendulum/kalman.py):

| We tell the filter | Value |
|---|---|
| Typical angle sensor error | 0.5° |
| Typical position sensor error | 2 mm |
| Typical unknown push on the cart | 1 N |

The first two can be measured on a real sensor by leaving it still. The third is a judgement about how far to trust the model.

![Estimates compared with the truth](../systems/cart_pendulum/results/lesson4_estimates.png)

| Pole speed worked out by | Typical error |
|---|---|
| Differences of the sensor | 177°/s |
| Kalman filter | 1.8°/s |

## Putting it together

The LQR gains from lesson 3 do not change. They simply act on the estimate instead of the raw measurements:

![LQR with a Kalman filter](../systems/cart_pendulum/results/diagram_lqr_kalman.svg)

The combination is called **LQG** control. For a linear system you can design the controller and the filter separately and they still work together. This is the **separation principle**.

## Results

Simulated. Each controller ran with 20 different sets of random noise.

| Controller | Sensor noise | Recovers within 3 s | Slowest | Holds within ±0.05 m | Furthest |
|---|---|---|---|---|---|
| PID | 0.5°, 2 mm | 0 of 20 | never settles | 0 of 20 | ±0.417 m |
| LQR | 0.5°, 2 mm | 0 of 20 | never settles | 0 of 20 | ±1.061 m |
| **LQR and Kalman filter** | 0.5°, 2 mm | **20 of 20** | 1.65 s | **20 of 20** | ±0.042 m |
| LQR and Kalman filter | 1°, 4 mm | 4 of 20 | never settles | 18 of 20 | ±0.071 m |

What to be honest about:

- **It has a limit.** With twice the noise the filter expects, it misses both targets in some runs.
- **PID was not given a fair chance.** We fed it raw differences. PID with a simple smoothing filter, or with this Kalman filter, would do much better.
- **The noise here is ideal:** random and centred on the true value. Real sensors also have a constant offset, called **bias**, which this filter cannot see. We meet that on the two-wheel robot.
- **It is worse against a steady push.** The filter does not know about the push, so its estimate is slightly wrong. The cart settles about 0.10 m off centre under 1 N, compared with 0.05 m for LQR alone with perfect sensors.

## A trap we hit

The textbook formula for updating the uncertainty, $P = (I - LC)P^-$, made the first version crash. Rounding made $P$ slightly lopsided, and because the pole is unstable the error grew at every step. A longer formula that is equal on paper, called the **Joseph form**, keeps $P$ healthy. This matters on the ESP32, where numbers have fewer digits.

## Try it on the dashboard

Under **Sensors**, set the angle noise to 0.5° and the position noise to 2 mm. The plots always show the true motion.

1. Compare **PID**, **LQR** and **LQR with Kalman filter**. Watch the force plot.
2. Keep the filter and raise the angle noise. When does it stop coping?
3. Set **Believed angle noise** very low while the real noise is high. The filter trusts bad sensors and gets jumpy.
4. Set **Believed unknown push** to its lowest value and push the cart. The filter is slow to believe that anything pushed it.

## Run it yourself

```powershell
.venv\Scripts\python systems\cart_pendulum\lesson4_kalman.py
```
