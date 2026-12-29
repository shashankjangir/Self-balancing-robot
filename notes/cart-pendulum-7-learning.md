# Cart pendulum, lesson 7: reinforcement learning

Every controller so far was designed. We wrote down a model and worked out what to do. Here the controller starts with no knowledge at all, and gets better by practising.

**No policy has been trained yet.** You start the training, on the dashboard. This lesson explains what will happen, and the results table fills in afterwards.

## The idea

A child does not learn to balance a broom from equations. They try, it falls, and they do a little more of what worked. **Reinforcement learning** (RL) is the same loop:

1. Look at the **state**: cart position, pole angle and both speeds.
2. Choose an **action**: a force.
3. Receive a **reward**: a number that says how good this moment is.
4. After many moments, change the choices so that good moments become more common.

![The learning loop](../systems/cart_pendulum/results/diagram_learning.svg)

The rule that turns a state into an action is called the **policy**. LQR's policy is $F=-Ks$, with four numbers in $K$. Ours is a small **neural network** with about 4,600 numbers. A network can bend its answer in ways a straight line cannot, so one policy may be able to both swing the pole up and balance it.

## The reward

You do not tell it how to balance. You only say what you like, through the reward. That makes the reward the most important choice in RL.

![The reward of each task at each pole angle](../systems/cart_pendulum/results/lesson7_reward.png)

| Task | It starts | The reward is high when | A try fails when |
|---|---|---|---|
| Balance | Leaning up to 20°, up to 0.5 m off centre | The pole is upright, the cart is central and the force is small | The lean passes 45° or the cart passes 0.95 m |
| Swing-up | Anywhere, mostly hanging | The pole is high, and calm once it is up | The cart passes 0.95 m or the pole spins too fast |

- The **balance** reward is built from LQR's cost in lesson 3, so both are asked for the same thing.
- The **swing-up** reward has to grow gradually as the pole rises. If it were 0 everywhere except at the top, the policy would almost never see a reward and would have nothing to learn from.
- A failed try ends at once, so it earns nothing more. That is the only punishment needed.

Policies are good at finding loopholes. If the reward for a high pole ignored the cart, the policy could race to the end of the rail while the pole stays up. When a trained policy does something odd, look at the reward first.

## How it improves: PPO

We use **PPO** (proximal policy optimisation), a common method for robots.

1. **Practise.** 256 copies of the cart run at once, 64 decisions each. Every action gets some random variation. Without it, the policy would never find anything new.
2. **Judge.** A second network, the **critic**, learns to predict how much reward will follow from each state. An action is good if things went *better than the critic expected*. That is fairer than looking at the reward alone, which is also low in a bad situation that was handled well.
3. **Adjust.** Make the better actions a bit more likely and the worse ones less likely.
4. **Not too far.** One round may change the odds of an action by only about 20%. That limit is PPO's main idea. A big step based on one round of luck can ruin a policy that was working.

Then it all starts again. One round is 16,384 decisions.

It is written in plain NumPy in [learning.py](../common/learning.py), so there is nothing extra to install. The same code trains all five systems.

**Practice is not in MuJoCo.** It uses the hand-derived equations from lesson 1, which run hundreds of copies much faster. The result is then tested in MuJoCo. Since lesson 1 showed that the two agree, this is safe here. On a real robot, the gap between practice and reality is one of the hardest parts of RL.

## Train it

On the dashboard, open **Training**, choose **Balance**, leave 10 minutes and press **Start**. You can keep using the simulation meanwhile.

- The **score** is the average reward, from 0 to 1. Expect it to be uneven.
- **Lasts 10 s** is the share of test starts that survive 10 seconds.
- The best policy so far is saved as it goes, so you can stop at any time.
- Choose the learned controller to watch it. It picks up better policies while the training goes on.

Or without the dashboard:

```powershell
.venv\Scripts\python systems\train.py cart-pendulum balance --minutes 10
```

Then try `swing-up`. It is harder and will probably need longer. We have not measured how long either one takes.

## Results

Simulated. The learned column fills in when you run this lesson's script after training.

| Target | Required | Designed (LQR or plan) | Learned |
|---|---|---|---|
| Recover from a 10° lean | within 3 s | 0.63 s | Not trained yet |
| Hold the cart for 30 s | within ±0.05 m | ±0.014 m | Not trained yet |
| Swing up from hanging | within 10 s | 2.42 s | Not trained yet |

What to look for when you compare:

- **Precision.** LQR's force goes smoothly to zero. A learned policy often keeps small errors, so holding the cart within 0.05 m may be harder for it than recovering from a lean.
- **Sensor noise.** The policy practised with perfect measurements. Lesson 4's noise is something it has never seen.
- **Explaining it.** You can read LQR's four gains. You cannot read 4,600 weights, so you can only test it.

## When it is worth it

For balancing this cart, LQR takes a fraction of a second to design and comes with a clear explanation. RL is worth its cost when a good model or a good plan is hard to write down, such as walking over rough ground.

## Run it yourself

```powershell
.venv\Scripts\python systems\cart_pendulum\lesson7_learning.py
```

This tests saved policies. It never trains.
