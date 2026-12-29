# Ballbot, lesson 2: PID, twice

Lesson 1 split the ballbot into two planar problems. So we take the PID controller of the cart pendulum and run two copies.

![PID catching a diagonal lean of 12 degrees](../systems/ballbot/results/lesson2_pid.gif)

## The controller

Each copy has the two loops of [cart pendulum lesson 2](cart-pendulum-2-pid.md). The outer loop turns a position error into a small wanted lean. The inner loop turns the lean error into a torque.

![Block diagram of the two copies](../systems/ballbot/results/diagram_pid.svg)

For x:

$$\theta_{want} = -(K_{p,x}\,x + K_{i,x}\textstyle\int x\,dt + K_{d,x}\,\dot x)$$

$$T_x = K_{p,\theta}\,(\theta_x - \theta_{want}) + K_{d,\theta}\,\dot\theta_x$$

For y, replace every x by y. The gains are the same, because the machine is the same in both directions. Nothing passes from one copy to the other.

**The torques point in room directions.** If the robot has turned a little, "towards x" is no longer one of its own axes. So the last step before the motors turns the two torques into the body's own axes, using the direction it faces. We take that from the simulation. A real robot would estimate it with its inertial sensor.

## How strong must P be?

Hold the robot at a small lean. Gravity turns it over with $mgl\,\theta$. The motor works against that twice: directly, and by speeding up the ball. Setting the lean's acceleration to zero in the equations of lesson 1 gives the smallest useful gain:

$$K_{p,\theta} > \frac{mgl}{1 + ml/(rM)} = \frac{35.3}{3.48} \approx 10\text{ N m/rad}$$

Without the ball speeding up it would take 35. The small ball is a good lever: a little torque moves the support quickly.

| Gain | Value |
|---|---|
| Lean P | 25 N m/rad |
| Lean D | 5 N m s/rad |
| Position P | 0.10 rad/m |
| Position I | 0.03 rad/(m s) |
| Position D | 0.20 rad s/m |

The outer loop may ask for at most 8°. These gains were picked from five sets. All five met both targets.

## Building it up

The robot starts with a 5° lean, 30° round from x.

![Three stages of the controller](../systems/ballbot/results/lesson2_build_up.png)

- **P on the lean:** it rocks back and forth.
- **P and D:** the body stands still, but the robot rolls away, in both directions at once.
- **With the position loop:** it stays up and comes back.

It is the same story as on the cart, told twice.

## Every direction

A controller that is only tested along its axes might fail between them. So we lean the robot in eight directions. This is the path of the ball, seen from above:

![Path of the ball for eight directions](../systems/ballbot/results/lesson2_paths.png)

Each path is almost a straight line: out under the lean, back past the centre, and home. The two copies stay in step without talking to each other. This works because they have the same gains and neither is at a limit.

## Results

Simulated, with perfect measurements. Upright means the total lean, whichever way it points.

| Target | Required | Measured | Result |
|---|---|---|---|
| Recover from a 5° lean, slowest of 8 directions | within 3 s | 0.96 s | Pass |
| Hold position for 30 s | within ±0.10 m | ±0.020 m | Pass |

| Other measurements | Value |
|---|---|
| Largest lean caught along x | 15° |
| Largest lean caught diagonally | 20° |
| Off centre after 30 s of a steady 5 N push, without the I term | 0.50 m |
| The same with the I term | 0.00 m |

**Why is the diagonal better?** Each axis has its own limit of 3 N m. Diagonally both can work at full torque, which gives $\sqrt2$ times as much. The limit is a square, and a square reaches further at its corners.

## Try it on the dashboard

Choose **PID** and press Play.

1. While it runs, drag the head a little to one side with the mouse and let go.
2. Set **Lean D** to 0 and push it once.
3. Set **Lean P** to 8, below the smallest useful value, and press Reset and Play.
4. Set the three **Position** gains to 0 and push it diagonally. It keeps rolling.
5. Set **Target x** to 1 m. It goes well past and creeps back. Set **Position I** to 0 and try again.

## Run it yourself

```powershell
.venv\Scripts\python systems\ballbot\lessons_ballbot.py 2
```
