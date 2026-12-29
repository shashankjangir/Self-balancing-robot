# Ballbot, lesson 5: moving 1 m and stopping

Balancing holds the robot in one place. Now it has to go somewhere, quickly, and stop there without falling.

![A planned diagonal move of 1 m](../systems/ballbot/results/lesson5_move.gif)

## Why not just move the target?

The simplest idea is to tell the controller that the target is now 1 m away. LQR falls over.

Its rule is torque = −K × error. An error of 1 m asks for 9.66 N m at once, more than three times the limit. The motor pulls the ball backwards at full torque to make the body lean forwards. The lean passes 13° after 0.23 s, and lesson 3 showed that LQR cannot catch more than 13° along x.

LQR is not broken. It was designed for small errors, and 1 m is not small.

## Planning the move

**Trajectory optimisation** works out the whole motion beforehand, as in [cart pendulum lesson 5](cart-pendulum-5-swing-up.md). We ask for the motion with the least torque squared that obeys these rules:

| Rule | Value |
|---|---|
| Physics | The equations of lesson 1, at each of 50 pieces |
| Start and end | Still and upright, 1 m apart |
| Time | 2.5 s |
| Torque | At most 2 N m on each axis, leaving a third for corrections |
| Lean | At most 10° on each axis |

There are two torques now, so the plan has 10 numbers at each point, 510 in all. It is solved by [plan_ballbot.py](../systems/ballbot/plan_ballbot.py).

**We first asked for 2.0 s, and the solver found no answer.** A quick estimate shows why. Adding the two equations of lesson 1 (the first times $r$) removes the torque. For a steady acceleration $a$ and a small lean this leaves:

$$\theta = \frac{rM + ml}{mgl}\,a \approx 8.2°\text{ for every m/s}^2$$

Covering 1 m in 2 s needs at least 1 m/s² all the time, so 8.2° even if the lean could switch from forwards to backwards in an instant. It cannot. A lean limit is really a limit on acceleration.

## What the plan does

![The two moves](../systems/ballbot/results/lesson5_moves.png)

The dotted line is the plan, and the coloured lines are what happened. In the diagonal move x and y are the same, so their lines lie on top of each other.

1. The ball first rolls **backwards** by 4 cm, which tips the body forwards.
2. The body leans forwards while the robot speeds up.
3. Halfway, the ball overtakes the body, which leans back to brake.
4. The ball goes 4 cm past the end and returns, which brings the body upright.

Nobody told it to start backwards. It is the only way to get a lean.

The robot follows the plan with time-varying LQR, as in the cart pendulum's swing-up: planned torque, plus a correction for any difference from the plan.

## Results

Simulated. "Arrived" means within 5 cm of the end and within 1° of upright, for good. The project plan set no target for the time, so there is no pass or fail.

| Method | Arrived after | Most lean | Most torque on one axis | Effort |
|---|---|---|---|---|
| **Saved plan, along x** | **2.41 s** | 8.5° | 1.91 N m | 3.9 |
| **Saved plan, diagonal** | **2.41 s** | 8.5° | 1.34 N m | 3.9 |
| PID, target moved along x | not in 6 s | 8.3° | 2.50 N m | 2.0 |
| LQR, target moved along x | falls | falls | 3.00 N m | - |
| MPC, target moved along x | 2.61 s | 12.2° | 3.00 N m | 5.9 |
| PID, target moved diagonally | not in 6 s | 8.7° | 1.77 N m | 2.2 |
| LQR, target moved diagonally | 2.27 s | 17.6° | 3.00 N m | 14.2 |
| MPC, target moved diagonally | 2.50 s | 15.4° | 3.00 N m | 8.7 |

- **LQR survives the diagonal jump** because each axis sees only 0.71 m, and both motors help. It leans 17.6° on the way, 0.4° less than the lean from which it still recovers at a standstill. That is luck, not design.
- **PID does not fall**, because its outer loop may ask for at most 8°. But its I term adds up during the whole trip and carries it to 1.28 m. It needs 10 s to settle. Without the I term it arrives after 4.8 s.
- **The two plans cost the same.** The diagonal move shares the work between both axes.

The plan under worse conditions:

| Condition | Result |
|---|---|
| The planned torques alone, without feedback | falls |
| Usual sensor noise and a Kalman filter | arrives after 2.41 s |
| Body 2 kg heavier and centre of mass 4 cm higher than planned | arrives after 2.74 s |

## Going round in circles

A circle needs no optimiser. The position, speed and lean on a circle can be written down. The lean always points to the middle, like a cyclist in a bend. We tested how much it helps to tell LQR all of this, and not only the position:

| Circle | Told the position only | Told position, speed and lean |
|---|---|---|
| 0.3 m, 8 s per lap | 225 mm | 28 mm |
| 0.5 m, 8 s per lap | 375 mm | 46 mm |
| 0.5 m, 5 s per lap | 570 mm | 109 mm |

The table shows the typical distance from the target. Told only the position, LQR also tries to stand still and upright, so it hangs far behind. The rest of the error remains because we do not tell it the torque that the circle needs. The saved plan does include its torques.

## Try it on the dashboard

1. Choose **Planned move: 1 m along x** and press Play. Press Reset to see it again. Then try the diagonal one.
2. Hold the robot back with the mouse during the move and let go.
3. Raise **Body mass** to 12 kg and repeat.
4. Choose **LQR**, press Play, and set **Time per lap** to 8 s. Change **Circle radius** while it runs.
5. With **LQR**, move **Target x** slowly to 1 m with the slider, then in one jump.

## Run it yourself

```powershell
.venv\Scripts\python systems\ballbot\plan_ballbot.py
.venv\Scripts\python systems\ballbot\lessons_ballbot.py 5
```
