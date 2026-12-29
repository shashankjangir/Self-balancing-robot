# Ball and plate, lesson 3: LQR and a moving goal

LQR works exactly as in [cart pendulum lesson 3](cart-pendulum-3-lqr.md): say how much error and effort you accept, and the maths gives the gains. This lesson is about two new things: two inputs at once, and a goal that moves.

## Two inputs, one table of gains

The state has six numbers and there are two tilts to choose, so $K$ is now a table with 2 rows and 6 columns:

$$\begin{bmatrix}u_x\\u_y\end{bmatrix} = -K\,(s - s_{goal})$$

We accept a ball error of 20 mm and a tilt of 3°. LQR finds:

| Gain on | Value |
|---|---|
| Position | 2.59 rad/m |
| Tilt | 0.30 |
| Speed | 0.98 rad·s/m |

The row for $u_x$ uses only $x$, $\alpha$ and $\dot x$. The other three gains in it are 0. LQR was free to mix the two directions, and found no reason to. So LQR has rebuilt our two PD loops, with nearly the same gains as our PID (3 and 1.1), plus a small term for the tilt.

## A goal that moves

![Following a goal](../systems/ball_and_plate/results/diagram_tracking.svg)

For a circle of radius $R$ with one turn every $P$ seconds, the goal is a place *and a speed*:

$$x_{goal}=R\cos\frac{2\pi t}{P} \qquad \dot x_{goal}=-\frac{2\pi R}{P}\sin\frac{2\pi t}{P}$$

Why does the speed matter? If you give only the place, the goal speed is taken as 0. Then the speed term *brakes* the ball all the time, and it can keep moving only by staying behind. The distance it stays behind is about

$$\frac{\text{speed gain}}{\text{position gain}}\times\text{speed} = \frac{0.98}{2.59}\times 63\ \text{mm/s} = 24\ \text{mm}$$

![The circle with and without a goal speed](../systems/ball_and_plate/results/lesson3_circle.png)

| Circle, RMS error | PID | LQR |
|---|---|---|
| Goal has a place and a speed | 3.4 mm | 4.8 mm |
| Goal is only a place | 23.7 mm | 24.0 mm |

The right-hand picture is worth a second look. LQR's path lies right on top of the circle, and still the error is 24 mm. The ball is on the right road, but late.

With the goal speed, the ball runs slightly *outside* the circle. To go round a circle it must be pushed towards the middle all the time, and the controller needs an error to ask for that push.

## Results

Simulated, with perfect measurements.

| Target | Required | PID | LQR | LQR result |
|---|---|---|---|---|
| 100 mm away to within ±10 mm | within 3 s | 0.70 s | 0.75 s | Pass |
| Follow the circle, RMS error | under 15 mm | 3.4 mm | 4.8 mm | Pass |

PID is slightly better at both, because its gains are slightly higher. Nothing deeper than that.

## Why not push harder?

Accepting more tilt gives higher gains, and at first a quicker ball:

| Accepted tilt | Speed gain | Arrives, servo lag 0.05 s | Arrives, servo lag 0.02 s |
|---|---|---|---|
| 1° | 0.54 | 1.14 s | 1.64 s |
| 2° | 0.78 | 0.85 s | shakes |
| 3° | 0.98 | 0.75 s | shakes |
| 5° | 1.30 | 0.64 s | shakes |
| 10° | 1.93 | shakes | never |

At 10° the plate suddenly shakes between its limits. And **a faster servo makes it worse**. LQR's own model predicts neither. The reason is the contact offset that we left out in lesson 1.

When the command jumps by $\Delta u$, the plate starts to turn at a speed of $\Delta u/T$. The offset turns that into a kick of the ball in the wrong direction:

$$\Delta \dot x = -\tfrac57 H\,\frac{\Delta u}{T}$$

The controller sees this speed and answers with $K_v \times$ the kick. That is a new jump of the command, which gives a new kick. If each jump is bigger than the last, the plate shakes. So we need:

$$K_v\,\frac{5}{7}\frac{H}{T} < 1$$

With $H = 36$ mm this gives a largest speed gain of 1.94 for a lag of 0.05 s, and 0.78 for 0.02 s. The table agrees with both.

Two lessons from this:

- **LQR is only as good as its model.** It is optimal for the equations that we gave it.
- **Leave a margin.** We first used 5°, which passed both targets but went wrong in harder tests near the edge of the plate. That is why we use 3°.

The Kalman filter of lesson 4 smooths the speed, so it hides these kicks and removes most of the problem.

## Try it on the dashboard

Choose **LQR** and press Play.

1. Set **Circle radius** to 0.06 m, then lower **Time for one circle**. When does the ball fail to keep up?
2. Set **Accepted tilt** to 0.01 rad, then 0.1 rad, and drag the ball each time.
3. Switch the filter off under Sensors and set **Servo lag** to 0.02 s. A better servo, and the ball is thrown off.
4. Set **Accepted ball error** to 0.1 m. LQR becomes lazy.

## Run it yourself

```powershell
.venv\Scripts\python systems\ball_and_plate\lessons_ball_and_plate.py 3
```
