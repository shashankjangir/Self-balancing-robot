# Ball and plate, lesson 4: seeing with a camera

A real ball and plate watches the ball with a camera. The position it gives is a little wrong every time, and it gives no speed at all.

The filter is the one from [cart pendulum lesson 4](cart-pendulum-4-kalman.md): predict with the model, then correct with the measurement. Read that first. Here we look at what is different.

## The sensors

| Sensor | Typical error |
|---|---|
| Camera: ball position | 1 mm |
| Servo angles: plate tilt | 0.2° |
| Ball speed | not measured |

Without a filter, speed is the change in position divided by 4 ms. Two errors of 1 mm divided by 4 ms give about 350 mm/s of false speed. The ball itself rolls at only 63 mm/s on our circle.

![With and without the filter](../systems/ball_and_plate/results/lesson4_noise.png)

| Speed worked out by | Typical error |
|---|---|
| Differences | 367 mm/s |
| Kalman filter | 6 mm/s |

Notice that the ball does not fall without the filter. The servos are too slow to follow the wild commands, so they smooth them a bit. But look at the bottom plot: a real servo would be worn out quickly, and the targets are missed.

## Results

Simulated, 20 sets of random noise for each row.

| Controller | Filter | Arrives within 3 s | Slowest | Circle under 15 mm | Worst RMS |
|---|---|---|---|---|---|
| PID | none | 3 of 20 | never | 2 of 20 | 17.9 mm |
| **PID** | **Kalman** | **20 of 20** | 0.74 s | **20 of 20** | 3.5 mm |
| LQR | none | 6 of 20 | never | 0 of 20 | 19.3 mm |
| **LQR** | **Kalman** | **20 of 20** | 0.76 s | **20 of 20** | 4.9 mm |

PID gets the same filter here, which the cart pendulum lesson did not do. It then works just as well as LQR. The filter matters far more than the choice of controller.

## Telling the filter that hands exist

The filter must be told what the model does not know. On the cart we said "an unknown push on the cart". Here the matching sentence would be "the servos may tilt by an unknown amount". But the tilt is *measured*, so the filter knows that it did not happen. It then trusts its idea of the ball's speed almost completely.

That is wrong when a hand flicks the ball, or when the bench is not level. Nothing in the filter allows a change of speed without a tilt. So we added one more number: how much the ball's speed may change by itself in a second.

| Unknown change of speed | Off centre, bench 1° off level | Flicked at 0.2 m/s: ball gets to |
|---|---|---|
| 0 | 27.0 mm | 68.5 mm |
| 0.02 m/s (used) | 12.7 mm | 42.2 mm |
| 0.2 m/s | 9.9 mm | 31.9 mm |

A larger number makes the filter quicker to believe a surprise, but it also lets more noise through. We chose 0.02 m/s from this comparison.

The first row is a trap. In every test without a flick or a slope, that filter looked fine. **A filter that is too sure of its model fails quietly**, and you see it only when something unexpected happens.

## A real camera is slower

Our simulated camera gives 250 pictures a second. An ordinary one gives 30 to 60. So we also tried a camera that gives a new picture only every fifth step (50 Hz), with 5 sets of noise:

| Camera | Arrives within 3 s | Slowest | Circle under 15 mm | Worst RMS |
|---|---|---|---|---|
| 250 Hz, filter | 5 of 5 | 0.75 s | 5 of 5 | 4.9 mm |
| 50 Hz, no filter | 0 of 5 | 3.82 s | 0 of 5 | 17.7 mm |
| 50 Hz, filter thinks every picture is new | 5 of 5 | 0.73 s | 5 of 5 | 4.8 mm |
| 50 Hz, filter skips old pictures | 5 of 5 | 0.76 s | 5 of 5 | 4.9 mm |

With the filter, 50 Hz is fast enough for these two targets. Between pictures the filter carries on with the model, and the ball does not move far in 20 ms.

The correct way is the last row: predict at every step, and correct only when there is a new picture. We expected a clear difference between the last two rows and did not find one.

This test leaves something out. A real picture also arrives *late*, because it takes time to send and to search for the ball. That delay is not simulated, and it may matter more than the picture rate.

## Try it on the dashboard

Set **Sensor noise** to 1.

1. Choose **LQR** and switch the filter off and on. Watch the tilt plots.
2. Raise the noise to 5 with the filter on.
3. Flick the ball with the mouse while it runs.
4. Change **Servo lag** to 0.2 s. The filter still believes 0.05 s. How well does it cope?

## Run it yourself

```powershell
.venv\Scripts\python systems\ball_and_plate\lessons_ball_and_plate.py 4
```
