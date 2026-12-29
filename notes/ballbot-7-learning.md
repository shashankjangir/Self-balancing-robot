# Ballbot, lesson 7: learning to balance

All the controllers so far were designed from the equations. Here a small neural network has to find out by trying.

**No policy has been trained yet, so this lesson has no results.** Training is yours to start. This note explains what will happen.

The method is called PPO. It is the same program for all five systems, in [learning.py](../common/learning.py). [Cart pendulum lesson 7](cart-pendulum-7-learning.md) explains how it works. This note covers what is special about the ballbot.

## What the network sees and does

| | On the ballbot |
|---|---|
| **State**, what it sees | 10 numbers: position (2), sine and cosine of each lean (4), speeds (2), lean rates (2) |
| **Action**, what it chooses | 2 numbers from −1 to 1, times 3 N m: the torques towards x and y |
| How often | 50 times a second. Each choice is held for 20 ms |
| Size | Two hidden layers of 64 |

The designed controllers act 250 times a second. The network decides less often, which makes it easier to learn which choice led to what.

## The reward

After every choice it gets a score from 0 to 1:

$$\text{reward} = e^{-\text{cost}/20}, \qquad \text{cost} = \left(\tfrac{x}{0.1}\right)^2 + \left(\tfrac{y}{0.1}\right)^2 + \left(\tfrac{\theta_x}{5°}\right)^2 + \left(\tfrac{\theta_y}{5°}\right)^2 + \left(\tfrac{T_x}{1}\right)^2 + \left(\tfrac{T_y}{1}\right)^2$$

These are the numbers that we gave LQR in lesson 3. So the two have the same wishes, and a comparison will be fair. Standing still and upright at the centre scores 1. Leaning 5° both ways with no torque scores 0.90. Standing 0.5 m from the centre scores 0.29.

## A try

- **Start:** a random position up to 0.5 m from the centre on each axis, leans up to 10° on each axis, and some speed.
- **Fail:** a lean past 30° on either axis, or more than 2 m from the centre. The score for that moment is 0, and the try ends.
- **End:** after 10 s, if nothing went wrong.

A lean of 10° on both axes with a speed in the same direction is a hard start. Some starts may be impossible to save, so do not expect 100%.

## What to expect

These are expectations, not results.

- **It is harder than the cart pendulum.** At first the network moves at random, and a random ballbot falls within about a second. It has to learn two directions at the same time.
- **Nobody tells it that x and y are separate**, or that they work the same way. LQR read that from the model. The network has to discover it from experience, and may never do so exactly. A trained policy may be better in one direction than in another, so the lesson script tests eight.
- **It learns on the equations of lesson 1**, which are much faster to run than MuJoCo, and is then tested in MuJoCo. The two are close, but not the same when it leans diagonally.

We ran a single round of practice to check that the program works on this system. We threw the result away.

## Train it

On the dashboard, choose **Ballbot**, open **Training**, pick **Balance** and start. You can choose **Learned: balance** under Control while it is still training, and watch it improve.

Or run it in PowerShell:

```powershell
.venv\Scripts\python systems\train.py ballbot balance --minutes 10
```

Then make the results table, and fill in the "Learned" column of lesson 8:

```powershell
.venv\Scripts\python systems\ballbot\lessons_ballbot.py 7
.venv\Scripts\python systems\ballbot\lessons_ballbot.py 8
```

Until then, the script prints "Not trained yet".

## Try it on the dashboard

After training:

1. Start it with a lean of 5° towards x, then towards y, then both. Is it equally good?
2. Set the noise to 1 × usual, with and without the Kalman filter.
3. Move **Target x** a little. The policy was only ever trained to go to the centre, but it sees the distance to the target, so small moves should work.
4. Change **Body mass**. It was trained on one robot only.
