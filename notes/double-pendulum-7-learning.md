# Double pendulum, lesson 7: learning by trying

**No policy has been trained yet, so this lesson has no results.** It explains what would be learned and how to start.

## The idea

Every method so far used our equations to work out the force. In **reinforcement learning** a program tries things, gets a score, and slowly does more of what scored well. [Cart pendulum lesson 7](cart-pendulum-7-learning.md) explains the method, called PPO.

What it learns is a **policy**: a small neural network that takes the state and gives a force.

It takes the place of $F = -Ks$ in lesson 3: the same six numbers go in, and one force comes out. But it need not be a straight-line rule.

## What it sees and does

| Part | Here |
|---|---|
| State | Cart position, three speeds, and the sine and cosine of both angles: 8 numbers |
| Action | One number from −1 to 1, times 20 N |
| A decision lasts | 20 ms, five control steps |
| A try lasts | 10 s at most |

The sine and cosine are used because 179° and −179° are nearly the same place, but look far apart as numbers.

The 20 ms matters here. The folding pattern doubles every 63 ms, so the policy gets only about three decisions in that time. The other controllers get about sixteen.

## Two tasks

| | Balance | Swing-up |
|---|---|---|
| Starts | Each rod within ±5°, cart within ±0.3 m | Half hanging, a quarter anywhere, a quarter nearly upright |
| A try fails when | A rod passes 45°, or the cart reaches 1.5 m | The cart reaches 1.5 m, or something moves absurdly fast (15 m/s or 50 rad/s) |
| Reward | Near 1 when upright, centred and gentle | Mostly for height, more for being upright and slow, less away from the centre |

**Why swing-up starts are mixed.** Starting only from hanging, the policy might never reach the top by chance, so it would never learn what to do there. Some tries therefore begin near the top. It can learn the end of the task before the beginning.

**The reward for swinging up.** Each rod has a height from 0 (hanging) to 1 (upright), $p_1$ and $p_2$:

$$h = 0.4\,p_1 + 0.6\,p_1 p_2 \qquad\qquad r = \left(0.6\,h + 0.4\,h^4 e^{-(\omega_1^2+\omega_2^2)/50}\right) e^{-x^2}$$

The upper rod counts only if the lower one is up. The $h^4$ part is almost nothing until both rods are near the top, and there it rewards moving slowly.

## Training it

On the dashboard, open the **Training** panel, choose **Balance** and a time, and start. Or:

```powershell
.venv\Scripts\python systems\train.py double-pendulum balance --minutes 10
```

```powershell
.venv\Scripts\python systems\train.py double-pendulum swing-up --minutes 60
```

Begin with **Balance**. We do not know how long either task needs, and swing-up may not be learned at all in an hour. If so, that is a result too.

We checked only that a round of training runs for both tasks without errors.

## What to look for

- Does it pass the three targets that LQR passes?
- Does it hold still, or does it tremble? A policy is rewarded for being near upright, not for being exactly there.
- Does it catch 8.5° when the rods lean opposite ways, as LQR does?
- For swing-up, compare its way up with the plan of lesson 5.

## Results

| Target | Required | Learned policy |
|---|---|---|
| Recover from 3°, same way | within 5 s | Not trained yet |
| Recover from 3°, opposite ways | within 5 s | Not trained yet |
| Upright for 30 s from 0.5° | within ±1° | Not trained yet |
| Swing up and stay within ±1° | within 15 s | Not trained yet |

After training, the command below fills in the same table in `results/lesson7_targets.md`.

## Try it on the dashboard

1. Train **Balance** for a few minutes. Then choose **Learned: balance** and start at 3° on both rods.
2. Leave it selected while another training run is going. It picks up each better policy.
3. Compare its force with LQR's.

## Run it yourself

```powershell
.venv\Scripts\python systems\double_pendulum\lessons_double_pendulum.py 7
```
