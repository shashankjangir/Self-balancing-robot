# Ball and plate, lesson 7: learning by trying

So far we wrote down equations and worked out what to do. In **reinforcement learning** a small neural network tries things out, and gets a score.

**No policy has been trained yet for this system, so this lesson has no results.** It explains what will be learned and how you can start it.

## The idea

- A **policy** is a function from the state to the inputs, like $-Ks$ in LQR. Here it is a small neural network, and it starts out knowing nothing.
- At each moment it gets a **reward**, a number that says how good that moment was.
- Hundreds of simulated plates are tried together, each with some random variation in the tilts. Variations that led to more reward than expected are made more likely.

The method is called **PPO**. It changes the policy only a little in each round, so that one lucky try cannot ruin what was already learned. The code is in [learning.py](../common/learning.py).

## What is learned here

There is one task, called **hold**: bring the ball to the middle and keep it there.

| Part | For this system |
|---|---|
| State (what the network sees) | Ball position, both tilts and ball speed: 6 numbers |
| Action (what it decides) | The two tilt commands, each from −12° to 12°, 50 times a second |
| Start of each try | Ball up to 100 mm from the middle in x and y, moving at up to 0.15 m/s in each, plate tilted by up to 5° |
| A try fails when | The ball is more than 150 mm from the middle in x or y |
| A try ends after | 10 s |

The reward at each moment is

$$\exp\left(-\frac{1}{20}\left[\frac{x^2+y^2}{(20\text{ mm})^2} + \frac{u_x^2+u_y^2}{(3°)^2}\right]\right)$$

It is 1 when the ball is in the middle and the plate is level, and close to 0 when the ball is far away. The sizes 20 mm and 3° are the ones that LQR uses. So both are told to care about the same things, which makes the comparison fair.

## What to expect

This should be one of the easier systems to learn. A ball on a level plate does not run away by itself, so even a poor policy survives for a while and gets some reward to learn from. A pole gives much less time.

Some things to keep in mind when you look at your result:

- The policy practises on the simple equations of lesson 1, because they are fast. It is then tested in MuJoCo, which also has the contact offset. A policy that learned sudden moves may shake there.
- It is trained with the goal in the middle. To follow a circle, we give it the difference between the ball and the goal. That trick worked for LQR. For a policy it is a fair guess, not a promise.
- It has no I term, so expect an error on a bench that is not level.
- It cannot see the edge of the plate when the goal is not in the middle.

## Train it

On the dashboard, open **Training**, choose **Hold** and press Start. You can stop at any time, and the best policy so far is kept. Then choose **Learned: hold** under Control.

Or from PowerShell. The task is called `hold` here, not `balance`:

```powershell
.venv\Scripts\python systems\train.py ball-and-plate hold --minutes 10
```

## Results

| Target | Required | Learned |
|---|---|---|
| 100 mm away to within ±10 mm | within 3 s | Not trained yet |
| Follow the circle, RMS error | under 15 mm | Not trained yet |

After training, this command tests the policy and writes `results/lesson7_learned.md`:

```powershell
.venv\Scripts\python systems\ball_and_plate\lessons_ball_and_plate.py 7
```

## Try it on the dashboard

1. Train for one minute, then choose **Learned: hold**. Watch what a half-trained policy does.
2. Train for longer and compare the tilt plots with those of **LQR**. Which is smoother?
3. Push the ball further out than 100 mm, where the policy has practised less.
4. Set **Circle radius** to 0.06 m. It was never trained for that.
