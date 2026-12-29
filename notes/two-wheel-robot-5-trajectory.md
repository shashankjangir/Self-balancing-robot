# Two-wheel robot, lesson 5: move 1 m and stop

In lesson 3, LQR fell when asked to be half a metre away. The fault was in the question. Nothing can be 1 m away right now. This lesson works out a motion that the robot *can* make, and then follows it.

![Moving 1 m by plan](../systems/two_wheel_robot/results/lesson5_move.gif)

## The plan

The method is the one from [the cart pendulum's swing-up](cart-pendulum-5-swing-up.md). Cut the motion into 100 pieces, and choose all the states and volts at once, so that:

- it starts at rest at 0 m and ends at rest at 1 m, after 5 s
- every piece obeys the equations of motion
- it uses at most 6 V of the 7.4 V, so some is left for corrections
- the volts squared, added up, are as small as possible

The answer has a top speed of 0.23 m/s, leans at most 5.1° and uses at most 4.5 V.

**What the plan found.** Look at the first moment of the volts:

![The plan and what happened](../systems/two_wheel_robot/results/lesson5_move.png)

1. The volts go **negative** first. The wheels roll back a little and the body tips forwards.
2. Leaning forwards, it can speed up without falling.
3. In the middle it stands upright at a steady 0.23 m/s. It still needs 4.5 V, only to beat the back EMF.
4. To stop, the wheels run ahead, the body tips back, and it brakes.

You do the same when you start to run: you lean first. Nobody told the optimiser to do this.

## Following it

A plan alone is useless here. Lean doubles every 0.095 s, so the smallest error grows until it falls. We add the correction from the cart pendulum lesson: the planned volts, plus LQR gains that act on the *difference* from the plan.

$$V = V^*(t) - K(t)\,\big(s - s^*(t)\big)$$

That difference stays small all the way, so LQR never gets the huge error that made it fall.

## Results

Simulated, with real sensors and the Kalman filter from lesson 4. The plan document sets no target for this move. We measure when the robot is within 5 cm of the 1 m mark for good. We first chose 2 cm, and changed it to 5 cm after seeing that the gyro's bias alone leaves it 2.5 cm off.

| Method | Within 5 cm for good | Past the goal | Largest lean | Top speed |
|---|---|---|---|---|
| Plan with feedback | 4.59 s | never past it | 5.1° | 0.23 m/s |
| PID, asked for 1 m | 9.06 s | never past it | 6.5° | 0.26 m/s |
| LQR, asked for 1 m | falls | falls | falls | falls |
| Plan without feedback | falls | falls | falls | falls |

The plan is about twice as quick as PID, with a similar top speed. PID creeps up to the goal, because its distance loop asks for less speed as it gets closer.

**It stops 2.5 cm short.** That is the gyro's bias. The filter believes that the robot is turning slightly, so it settles at a slightly wrong place. With no gyro bias it ended 0.1 cm from the mark.

### A robot that is not as expected

| Changed | Within 5 cm for good | Off at 12 s |
|---|---|---|
| Nothing | 4.59 s | −0.025 m |
| Body 30% heavier | 4.59 s | −0.025 m |
| Battery at 6.6 V | 4.59 s | −0.025 m |
| Battery at 5 V | 4.59 s | −0.025 m |
| Gearbox friction 0.02 N·m | 4.52 s | −0.035 m |

The battery rows are the same because the move never needs more than 4.6 V. That is a benefit of planning: you know in advance what the motion will need.

This is not a promise at 5 V, though. When we began with a 5° lean on the dashboard instead of upright, 5.5 V was enough and 5 V was not. Very little is left there for corrections.

## Limits

- The move has a fixed length and time. Another distance needs another plan, or a controller that plans as it goes. That is lesson 6.
- Its turning part is trivial, as the path is straight.

## Try it on the dashboard

1. Choose **Move 1 m by plan** and press Play. The status shows which part it is in.
2. Pull it a little while it moves. It catches up with the plan. If it is pulled too far, it goes back to the start and tries again.
3. Lower **Battery** until the move fails.
4. Compare with **PID** and **Go to** set to 1 m.

## Run it yourself

```powershell
.venv\Scripts\python systems\two_wheel_robot\plan_two_wheel_robot.py
.venv\Scripts\python systems\two_wheel_robot\lessons_two_wheel_robot.py 5
```

The first command works out the plan again. The second one follows the saved plan.
