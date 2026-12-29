# Ball and plate, lesson 2: one PID loop for each direction

The cart pendulum needed two loops, one inside the other ([lesson 2 there](cart-pendulum-2-pid.md)). Here one simple loop is enough, and we use it twice.

## Two separate loops

In lesson 1 the two directions turned out to be almost independent. Tilt x moves the ball in x, and tilt y moves it in y. So we can treat them as two small problems that happen to share a ball:

![Two PID loops](../systems/ball_and_plate/results/diagram_two_loops.svg)

$$u_x = K_p\,(x_{goal}-x) + K_i\int (x_{goal}-x)\,dt + K_d\,(\dot x_{goal}-\dot x)$$

The formula for y is the same, with the same gains, because the plate is square.

| Gain | Value | In plain words |
|---|---|---|
| P | 3 rad/m | 10 mm off gives 1.7° of tilt |
| I | 0.5 rad/(m·s) | 10 mm off for 1 s adds 0.3° |
| D | 1.1 rad·s/m | rolling at 100 mm/s gives 6.3° of braking |

The D term uses the *difference* between the wanted speed and the real one. For a goal that stands still, that is just braking. For a moving goal, it lets the ball move along with it.

The gains were picked after comparing about six sets. They are not claimed to be the best.

## What each term does

![P, PD and PID](../systems/ball_and_plate/results/lesson2_build_up.png)

**P alone loses the ball.** On the left, the grey ball rolls through the middle at full speed, because P asks for no tilt there. It then swings further each time and rolls off. A lag in the loop makes this worse: the tilt is always a little late, and a late push adds energy.

**D brakes.** It starts tilting the other way before the ball arrives. This is the term that makes the system work.

**I removes a steady error.** On the right the whole bench is 1° off level, which the controller does not know. P and D settle 5.8 mm away, because they need an error to hold the plate level again. With I, the error shrinks to 0.5 mm after 15 s.

I is slow here on purpose. A larger I gets there sooner, but it also collects error during the first jump, and then the ball overshoots. While a servo is at its limit, the total is not increased. That is the **windup** protection from the cart pendulum.

## Results

Simulated, with perfect measurements.

| Target | Required | Measured | Result |
|---|---|---|---|
| 100 mm away to within ±10 mm | within 3 s | 0.70 s | Pass |
| Follow the circle, RMS error | under 15 mm | 3.4 mm | Pass |

| Controller | Arrives from 100 mm | Error after 15 s on a 1° bench |
|---|---|---|
| P only | falls off | - |
| P and D | 0.75 s | 5.8 mm |
| PID | 0.70 s | 0.5 mm |

This is a system on which PID does very well. There is one input for each thing that we want to control, and the two hardly disturb each other. The cart pendulum had one input for two things, which is why it was harder.

## Try it on the dashboard

Choose **PID** under Control and press Play.

1. Drag the ball while it runs, and let go.
2. Set **D** to 0. The ball swings wider and wider until it falls off.
3. Set **Circle radius** to 0.06 m. The ball follows the moving goal.
4. Set **D** to 2.5 and switch the filter off under Sensors. The plate shakes and throws the ball off. Lesson 3 explains why.

## Run it yourself

```powershell
.venv\Scripts\python systems\ball_and_plate\lessons_ball_and_plate.py 2
```
