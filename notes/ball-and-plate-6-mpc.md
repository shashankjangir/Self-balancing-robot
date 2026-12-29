# Ball and plate, lesson 6: MPC and the edge of the plate

LQR does not know that the plate ends. MPC does.

![MPC keeps the ball on the plate](../systems/ball_and_plate/results/lesson6_edge.gif)

The goal here goes round a circle that leaves the plate on the right. MPC follows it where it can, and runs along the edge where it cannot.

## What is the same

This is the method of [cart pendulum lesson 6](cart-pendulum-6-mpc.md): plan half a second ahead, use the first input only, and plan again 4 ms later. The model and the prices are those of our LQR.

| Limit | Value | Kind |
|---|---|---|
| Tilt command | ±12° | Hard: never broken |
| Ball position in x and y | ±130 mm (the plate ends at 150 mm) | Soft: may be broken at a price |

Now there are two inputs and six states. The plan has 25 points, and the solver handles both directions together.

## Results

Simulated, with perfect measurements.

| Target | Required | LQR | MPC | MPC result |
|---|---|---|---|---|
| 100 mm away to within ±10 mm | within 3 s | 0.75 s | 0.76 s | Pass |
| Follow the circle, RMS error | under 15 mm | 4.8 mm | 5.0 mm | Pass |

Away from the edge the two are nearly the same, as on the cart.

### Near the edge

![A circle that leaves the plate](../systems/ball_and_plate/results/lesson6_edge.png)

The table shows the furthest that the ball gets from the middle in x or y. The filtered runs have sensor noise, and the last column has perfect sensors.

| Test | LQR, filter | MPC, filter | MPC, no filter |
|---|---|---|---|
| Stop at 125 mm, coming from the other side | 133 mm | 129 mm | 136 mm |
| Stop at 140 mm, coming from the other side | 149 mm | 131 mm | 139 mm |
| Circle that leaves the plate | falls off | 143 mm | falls off |

In the second row the goal itself is beyond the limit. MPC refuses to go there and stops near 130 mm. LQR ends up 1 mm from the edge.

In the third row MPC goes 13 mm past its limit. The limit is soft, and the ball reaches it at an angle while the plate is also busy with the other direction. The 20 mm margin was needed.

## When a limit makes things worse

The first version of this MPC used the same high price for passing a limit as on the cart, 100. It *threw the ball off* the plate:

| Price of passing the limit | Stop at 140 mm | Circle that leaves the plate |
|---|---|---|
| 100 | 149 mm | falls off |
| 10 | 133 mm | falls off |
| 1 (used) | 131 mm | 143 mm |
| 0.1 | 137 mm | falls off |

Here is what happened. The ball comes 1 mm too close, and a high price says "stop it at any cost". So MPC slams the plate to 12°. A sudden tilt kicks the ball the wrong way (lesson 1), and far from the middle the plate's edge moves so fast that the ball can even leave the surface. MPC sees that the ball is now worse off, and slams again.

With a price that is too low, 0.1, it does not care enough. A price of 1 lies in between. We chose it after seeing these results, so a different test near the edge could still go wrong.

The same thing explains the last column of the table before. Without a filter, each kick looks like real speed, and MPC reacts to it.

**The point:** a tighter rule is not always a safer one. MPC does what is best for its *model*. If the model leaves out what a violent move does, then MPC will use violent moves.

### Limiting the tilt

You can also ask MPC to be gentle:

| Tilt limit | Arrives from 100 mm | Largest command |
|---|---|---|
| 12° | 0.75 s | 12.0° |
| 6° | 0.77 s | 6.0° |
| 3° | 0.87 s | 3.0° |

A quarter of the tilt costs only 0.12 s here. Most of the full tilt is wasted on kicks and on braking again.

### Time

A plan took typically 0.18 ms and at most 1.3 ms on one busy PC, within the 4 ms between steps. These times change from run to run and say nothing about a small computer such as the ESP32.

## Try it on the dashboard

Choose **MPC** and press Play.

1. Set **Target x** to 0.06 m and **Circle radius** to 0.1 m. Then switch to **LQR**.
2. Set **Keep the ball within** to 0.05 m, with a circle of 0.08 m. The ball draws a square with round corners.
3. Set **Tilt limit** to 3° and push the ball.
4. Repeat step 1 with the filter switched off.

## Run it yourself

```powershell
.venv\Scripts\python systems\ball_and_plate\lessons_ball_and_plate.py 6
```
