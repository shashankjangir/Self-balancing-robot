# Two-wheel robot, lesson 7: reinforcement learning

So far we always gave the controller a model. Here it gets none. It tries, is told how well it did, and slowly gets better.

**No policy has been trained for this robot yet, so there are no results in this lesson.** You start the training yourself, from the dashboard.

## The idea

A **policy** is a small neural network. The state goes in and the volts come out. At first its numbers are random, so it does nonsense.

1. **Try.** 256 simulated robots use the policy at once, each with some random variation.
2. **Score.** Every moment earns a reward between 0 and 1.
3. **Improve.** Nudge the network towards the actions that turned out better than expected.

Then repeat, thousands of times. The method is called **PPO**. Its main trick is to change the policy only a little in each round, so that one lucky try cannot ruin what it already knows. The code is in [learning.py](../common/learning.py).

## This robot's task

| | |
|---|---|
| **State it sees** | Distance, speed, lean speed, turning speed, and the sine and cosine of the lean and the heading |
| **Actions** | Forward volts (±7.4) and turn volts (±2), chosen 50 times a second |
| **Start of a try** | At random: up to 0.4 m away, 12° of lean, 30° of heading, 0.15 m/s, and 0.5 rad/s of lean and turning speed |
| **A try fails** | Past 35° of lean, or more than 1.5 m away |
| **A try ends** | After 10 s |

Sine and cosine are used because 359° and 1° are nearly the same direction, but look far apart as numbers.

### The reward

$$\text{reward} = e^{-\text{cost}/20}$$

The cost is LQR's from [lesson 3](two-wheel-robot-3-lqr.md): the squares of distance ÷ 0.1 m, lean ÷ 5°, heading ÷ 30° and volts ÷ 3 V, added together. Standing still in the middle gives 1. Some examples:

| Where it is | Cost | Reward |
|---|---|---|
| Still, upright, at the start | 0 | 1.00 |
| 5° of lean | 1 | 0.95 |
| 0.2 m away | 4 | 0.82 |
| 0.5 m away | 25 | 0.29 |
| Fallen | the try ends | 0, and nothing more |

Falling needs no special punishment. It simply ends the rewards.

## What to expect

These are guesses until you train it.

- The hard part is probably the **starts far from the middle**. LQR falls when it is 0.5 m away, because it goes too fast. The policy starts up to 0.4 m away and must find out about the speed limit by falling.
- It practises on the equations, with no sensor noise. The dashboard and the results table then test it in MuJoCo, with the Kalman filter in between.

## Train it

On the dashboard, open **Training**, choose **Balance** and a time, and press Start. You can choose **Learned: balance** as the controller while it trains, and watch it improve.

Or in PowerShell:

```powershell
.venv\Scripts\python systems\train.py two-wheel-robot balance --minutes 10
```

Then fill in the table:

```powershell
.venv\Scripts\python systems\two_wheel_robot\lessons_two_wheel_robot.py 7
```

| Target | Required | LQR | Learned |
|---|---|---|---|
| Upright for 30 s | lean under 30° | 5.0° at most | Not trained yet |
| Hold position for 30 s | within ±0.10 m | ±0.035 m | Not trained yet |

The LQR column uses real sensors and the Kalman filter.

## Try it on the dashboard

1. Train for 1 minute and look at the policy. Then train for 10.
2. Push it, and compare with **LQR**.
3. Set **Battery** to 6 V. The policy practised at 7.4 V. Does it cope?
4. Set **Go to** to 1 m. It never practised that far from the middle.
