# Ballbot, lesson 3: LQR with two inputs

The LQR recipe from the [cart pendulum](cart-pendulum-3-lqr.md) works here without changes. What is new is that there are two inputs, so the gains form a table.

## The gains are now a matrix

The state has eight numbers and there are two torques:

$$\begin{bmatrix}T_x\\T_y\end{bmatrix} = -K s, \qquad K\text{ has 2 rows and 8 columns}$$

We accept 0.1 m of position error, 5° of lean and 1 N m of torque, the same for x and y. LQR knows nothing about "two separate halves". It gets all eight numbers at once and may connect anything with anything. This is what it finds:

| | x | y | lean x | lean y | x speed | y speed | lean x rate | lean y rate |
|---|---|---|---|---|---|---|---|---|
| $T_x$ | −9.66 | 0 | −42.01 | 0 | −9.57 | 0 | −8.40 | 0 |
| $T_y$ | 0 | −9.66 | 0 | −42.01 | 0 | −9.57 | 0 | −8.40 |

**Look at the zeros.** Torque towards x uses only x numbers. LQR discovered by itself that the two directions do not affect each other near upright. The zeros are the decoupling of lesson 1, seen from the other side.

This is a useful habit on any machine: if a gain comes out as zero, the model says those two things are not connected. On the ball-and-plate and the double pendulum you can read the gains in the same way.

## Results

Simulated, with perfect measurements.

| Target | Required | PID | LQR | LQR result |
|---|---|---|---|---|
| Recover from a 5° lean, slowest of 8 directions | within 3 s | 0.96 s | 0.78 s | Pass |
| Hold position for 30 s | within ±0.10 m | ±0.020 m | ±0.016 m | Pass |

| Other measurements | PID | LQR |
|---|---|---|
| Largest lean caught along x | 15° | 13° |
| Largest lean caught diagonally | 20° | 18° |
| Off centre after 30 s of a steady 5 N push | 0.000 m | 0.257 m |
| Effort for one 5° recovery (torque squared, added over time) | 0.49 N²·m²·s | 0.66 N²·m²·s |
| Most torque of one wheel's motor, 5° diagonal | 0.90 N m | 1.52 N m |

![PID and LQR compared](../systems/ballbot/results/lesson3_comparison.png)

- **LQR is quicker and works harder.** It asks for more than 3 N m in the first moments and gets cut off by the limit.
- **LQR catches a little less.** Its position and speed terms use up torque that is badly needed for the lean. PID only ever asks for 8° of lean to go home, so its outer loop cannot get in the way much.
- **LQR has no I term**, so a steady push moves it 26 cm off centre.

![Largest lean caught in each direction](../systems/ballbot/results/lesson3_directions.png)

Both catch the most at 45°, where both axes can push at full torque.

## Which way does it face?

Nothing in our controllers knows or cares which way the robot faces. Is that safe? We started it leaning 5° **and** turning at 2 rad/s, about a third of a turn per second.

It was upright after 0.77 s, as usual. Friction in the drive slowed the turning to below 0.1 rad/s after 8.9 s, and it had turned 343° in total. So turning is harmless for balance, but it is not corrected: after a knock the robot may end up facing another way. A real ballbot would use the third wheel torque, $t_z$ from lesson 1, to hold its direction.

## Try it on the dashboard

Choose **LQR** and press Play.

1. Set **Accepted torque** to 0.5 N m, then to 3 N m, and push the robot each time.
2. Drag the body sideways by a deck's edge so that it turns. It keeps balancing while it spins down.
3. Set **Target x** to 1 m in one jump. LQR falls over. Lesson 5 explains why.
4. Raise **Centre of mass height** to 0.6 m. LQR still uses the old model. Does it cope?

## Run it yourself

```powershell
.venv\Scripts\python systems\ballbot\lessons_ballbot.py 3
```
