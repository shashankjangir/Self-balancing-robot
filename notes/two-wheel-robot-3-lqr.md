# Two-wheel robot, lesson 3: LQR

[Cart pendulum lesson 3](cart-pendulum-3-lqr.md) explains LQR. The recipe is the same here: linearise, say how much error you accept, and solve for the gains. This lesson is about what changes.

## Two inputs

The cart had one input and four state numbers, so $K$ was a row of four gains. The robot has two inputs and six state numbers, so $K$ is a table of twelve:

$$\begin{bmatrix} V \\ V_t \end{bmatrix} = -K\,[\,x,\ \theta,\ \psi,\ \dot x,\ \dot\theta,\ \dot\psi\,]^T$$

We accept:

| Error | Accepted |
|---|---|
| Distance | 0.1 m |
| Lean | 5° |
| Heading | 30° |
| Forward volts and turn volts | 3 V |

The result, in volts for each unit of error:

| Error in | Forward volts | Turn volts |
|---|---|---|
| Distance (m) | 28.9 | 0 |
| Lean (rad) | 66.8 | 0 |
| Heading (rad) | 0 | −5.69 |
| Speed (m/s) | 48.9 | 0 |
| Lean speed (rad/s) | 6.4 | 0 |
| Turning speed (rad/s) | 0 | −0.20 |

**Look at the zeros.** Nobody told LQR that turning and balancing are separate problems. It found that leaning says nothing about heading, and left those gains at zero.

**Distance and speed have the same sign as lean.** If the robot is too far forwards, LQR drives it *further* forwards for a moment. That tips it back, and then it can roll home. This is the same trick as on the cart.

PID's lean gains were 80 and 6. LQR's are 66.8 and 6.4. Two different roads led to nearly the same place.

## Results

Simulated, with perfect sensors, from a 5° lean.

| Target | Required | PID | LQR | LQR result |
|---|---|---|---|---|
| Upright for 30 s | lean under 30° | 5.0° at most | 5.0° at most | Pass |
| Hold position for 30 s | within ±0.10 m | ±0.018 m | ±0.018 m | Pass |

| Other measurements | PID | LQR |
|---|---|---|
| Largest starting lean caught | 17° | 17° |
| Largest push survived | 0.32 N·s | 0.34 N·s |
| Off centre after 15 s of a steady 0.3 N push | 0.001 m | 0.110 m |
| Effort to recover from 5° (volts squared, added over time) | 2.5 V²·s | 1.4 V²·s |

A push of 0.3 N·s is 3 N for a tenth of a second.

![PID and LQR catching an 8 degree lean](../systems/two_wheel_robot/results/lesson3_comparison.png)

- **Both catch the same lean.** At that point the battery is the limit, not the method.
- **LQR is smoother.** It uses a little over half the effort.
- **A steady push moves LQR and not PID.** PID has an I term that slowly learns the lean needed to resist. LQR has none. A gentle slope would do the same as a push.

## Where LQR fails

LQR adds up all the errors, however large. Ask it to be somewhere else, and the distance error alone can demand every volt:

| Asked to jump to | PID | LQR |
|---|---|---|
| 0.2 m | Stays up | Stays up |
| 0.3 m | Stays up | Stays up |
| 0.4 m | Stays up | Stays up |
| 0.5 m | Stays up | **Falls** |

PID survives because its distance loop may ask for only 0.15 m/s. LQR has no such rule and does not know that the motors have a top speed. Lesson 5 gives it a sensible path to follow, and lesson 6 tells the controller about the limit.

## Try it on the dashboard

1. Choose **LQR**. Set **Go to** to 0.3 m, wait, then set it back.
2. Press Reset, press Play, and set **Go to** to 1 m in one move. It falls. Do the same with **PID**.
3. Set **Accepted distance error** to 1 m. Now LQR hardly cares where it is, and a 1 m jump is gentler.
4. Raise **Centre of mass above the axle**. LQR still uses the old model. How high can you go?

## Run it yourself

```powershell
.venv\Scripts\python systems\two_wheel_robot\lessons_two_wheel_robot.py 3
```
