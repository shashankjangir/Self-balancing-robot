# Ball and plate, lesson 5: a planned move

There is nothing to swing up here. Instead we ask for a quick move from one corner of the plate to the opposite one, 283 mm along the diagonal, and a clean stop.

![The planned move](../systems/ball_and_plate/results/lesson5_move.gif)

## The plan

The method is the one from [cart pendulum lesson 5](cart-pendulum-5-swing-up.md). The move is cut into 50 pieces, and the computer chooses all states and tilts together:

| Rule | Value |
|---|---|
| Physics | Every piece obeys the equations of lesson 1 |
| Start and end | Still, at (−100, −100) mm and (100, 100) mm, with a level plate |
| Time | 1.1 s |
| Tilt command | At most 9°, which leaves 3° for corrections |
| Ball | Within 130 mm of the middle in x and in y |

Among all motions that obey the rules, it takes the one with the least tilt and the least *change* of tilt.

The result is easy to understand: tilt forwards to speed up, pass through level near the middle, tilt back to brake, and level out. Nobody wrote that down as a rule.

The plan is followed as before, with the planned tilt plus corrections from gains worked out along the way.

## Compared with simply jumping

LQR can make the same move with no plan. We just change its goal from one corner to the other.

![The move, three ways](../systems/ball_and_plate/results/lesson5_move.png)

Simulated, with sensor noise and the Kalman filter, 20 sets of noise. "Arrives" means that the ball stays within 10 mm of the corner from then on.

| Method | Typical arrival | Slowest | Furthest past the corner | Left to go after 1.1 s | Fell off |
|---|---|---|---|---|---|
| LQR, goal jumps | 0.98 s | 0.98 s | 7.3 mm | 2.6 mm | 0 of 20 |
| Plan with feedback | 0.95 s | 1.86 s | 6.8 mm | 6.3 mm | 0 of 20 |
| Plan, no feedback | never | never | - | 69.7 mm | 0 of 20 |

**The plan does not win.** It is about as fast as LQR on a typical run. On its slowest run it takes longer, because it goes just over the 10 mm line after arriving.

Why was the swing-up different? There, LQR's model was wrong at the start, so it could not even begin. Here the model is nearly the same everywhere, there is nothing in the way, and "tilt towards the goal, then brake" is already close to the best motion. **Planning pays off when the direct way does not work.** On this plate it does.

What the plan still gives you is that you know the path and the arrival time in advance, and that limits are considered before you start.

**Without feedback it misses by 70 mm.** The plan was made with the simple equations. The kick from lesson 1 makes the ball start backwards, and nothing corrects it. After the plan ends, LQR sees that the ball is not near the corner and takes it back to the start, which is why this row never arrives.

## Why not faster?

We tried other times, with a low and a high price on changing the tilt (5 sets of noise each):

| Planned time | Low price: arrives | Goes past by | High price: arrives | Goes past by |
|---|---|---|---|---|
| 1.0 s | 1.71 s | 16.5 mm | 1.48 s | 9.7 mm |
| 1.1 s | 1.59 s | 10.0 mm | 0.95 s | 6.7 mm |
| 1.3 s | 1.11 s | 4.8 mm | 1.10 s | 3.2 mm |
| 1.6 s | 1.37 s | 2.3 mm | 1.35 s | 1.7 mm |

Planning a *shorter* move makes the ball settle *later*. With little time, the plan uses the full tilt and changes it suddenly. The simple model says that this is fine. The real plate kicks the ball, and the corrections cannot catch up because the tilt is already near its limit.

So we chose 1.1 s and the high price after looking at this table. A plan is best when it stays away from the things that its model does not know.

## Try it on the dashboard

1. Choose **Planned move** and press Play. The ball first goes to the front left corner. Then the plan starts.
2. Press Reset to see it again. Try a different start position.
3. Push the ball during the move. If it gets more than 50 mm away from the plan, the controller goes back to the corner and starts again.
4. Set **Gravity** to 8 m/s². The plan was made for 9.81, but the feedback saves it. At 5 m/s² the ball falls too far behind, and the move starts again and again.
5. Choose **LQR** and move **Target x** and **Target y** from −0.1 to 0.1 m to compare.

## Run it yourself

```powershell
.venv\Scripts\python systems\ball_and_plate\plan_ball_and_plate.py
.venv\Scripts\python systems\ball_and_plate\lessons_ball_and_plate.py 5
```

The first command works out the plan again and saves it to `results/move_plan.csv`.
