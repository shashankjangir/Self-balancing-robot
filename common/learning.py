"""Reinforcement learning (PPO) for any Plant, in NumPy alone.

A policy is a small neural network that turns a state into inputs. It begins knowing nothing.
Hundreds of simulated copies try it at once, with some random variation, and each round nudges it
towards the actions that turned out better than expected.

Practice uses the hand-derived equations, which run hundreds of copies much faster than MuJoCo.
The dashboard and the lesson tables then test the result in MuJoCo.
"""

import os
import time
from pathlib import Path

import numpy as np

from control import Law

HOLD = 5  # control steps that each decision lasts: 5 x 4 ms = 20 ms
COPIES = 256
STEPS = 64  # decisions per copy in each round
TRY = 500  # decisions before a try ends: 10 s
WIDTH = 64
GAMMA, LAMBDA = 0.99, 0.95  # how far ahead rewards count
CLIP = 0.2  # how far one round may change the odds of an action
WANTED_KL = 0.01  # how much one round should change the policy


def look(plant, state):
    """The state as the network sees it. An angle becomes its sine and cosine."""
    rows = []
    for i, row in enumerate(state):
        rows += [np.sin(row), np.cos(row)] if i in plant.angles else [row]
    return np.stack(rows, axis=-1)


class Network:
    """Two hidden layers of tanh, trained with Adam."""

    def __init__(self, sizes, rng, last=1.0):
        self.weights = []
        for i, (a, b) in enumerate(zip(sizes, sizes[1:])):
            start, _ = np.linalg.qr(rng.standard_normal((max(a, b), min(a, b))))
            start = start if a >= b else start.T
            self.weights += [start * (last if i == len(sizes) - 2 else 1.4), np.zeros(b)]
        self.weights = [w.astype(np.float32) for w in self.weights]

    def __call__(self, x):
        self.layers = [x]
        for i in range(0, len(self.weights), 2):
            x = x @ self.weights[i] + self.weights[i + 1]
            if i < len(self.weights) - 2:
                x = np.tanh(x)
            self.layers.append(x)
        return x

    def slopes(self, back):
        """How the loss changes with each weight, given how it changes with the output."""
        found = []
        for i in reversed(range(0, len(self.weights), 2)):
            before = self.layers[i // 2]
            found = [before.T @ back, back.sum(axis=0), *found]
            back = (back @ self.weights[i].T) * (1 - before**2)  # tanh's own slope
        return found


class Adam:
    def __init__(self, weights):
        self.weights, self.t = weights, 0
        self.mean = [np.zeros_like(w) for w in weights]
        self.square = [np.zeros_like(w) for w in weights]

    def step(self, slopes, rate):
        size = np.sqrt(sum(float((s**2).sum()) for s in slopes))
        shrink = min(1.0, 0.5 / (size + 1e-8))
        self.t += 1
        for w, s, m, v in zip(self.weights, slopes, self.mean, self.square):
            s = s * shrink
            m += 0.1 * (s - m)
            v += 0.001 * (s**2 - v)
            w -= rate * (m / (1 - 0.9**self.t)) / (np.sqrt(v / (1 - 0.999**self.t)) + 1e-8)


class Practice:
    """Many copies of a system, run together on its equations of motion."""

    def __init__(self, plant, task, copies, rng):
        self.plant, self.task, self.rng = plant, task, rng
        self.state = plant.start_states(task, copies, rng)
        self.age = rng.integers(0, TRY, copies)  # so that the tries do not all end together

    def step(self, action):
        """Returns the reward, which copies failed, which ran out of time, and where they were."""
        plant = self.plant
        inputs = (np.clip(action, -1, 1) * plant.limits).T
        for _ in range(HOLD):
            self.state = plant.step(self.state, inputs, plant.period)
        reward = plant.reward(plant.wrap(self.state), inputs, self.task)
        failed = plant.failed(plant.wrap(self.state), self.task)
        failed |= ~np.isfinite(self.state).all(axis=0)
        self.age += 1
        late = (self.age >= TRY) & ~failed
        ended = np.nan_to_num(self.state.copy())
        again = np.flatnonzero(failed | late)
        if len(again):
            self.state[:, again] = plant.start_states(self.task, len(again), self.rng)
            self.age[again] = 0
        return np.where(failed, 0.0, np.nan_to_num(reward)), failed, late, ended


class Trainer:
    def __init__(self, plant, task, seed=0, copies=COPIES):
        self.plant, self.task = plant, task
        self.rng = np.random.default_rng(seed)
        self.practice = Practice(plant, task, copies, self.rng)
        self.copies = copies
        sees, acts = look(plant, self.practice.state).shape[1], len(plant.limits)
        self.actor = Network([sees, WIDTH, WIDTH, acts], self.rng, last=0.01)
        self.critic = Network([sees, WIDTH, WIDTH, 1], self.rng)
        self.spread = np.full(acts, np.log(0.6), dtype=np.float32)  # log of the random variation
        self.adam = Adam([*self.actor.weights, self.spread])
        self.critic_adam = Adam(self.critic.weights)
        self.mean, self.var, self.count = np.zeros(sees), np.ones(sees), 1e-4
        self.rate = 3e-4
        self.steps = 0

    def _see(self, state):
        return np.clip((look(self.plant, state) - self.mean) / np.sqrt(self.var + 1e-8), -10, 10).astype(np.float32)

    def _learn_scales(self, seen):
        """Keep a running mean and spread of what the network sees."""
        mean, var, count = seen.mean(axis=0), seen.var(axis=0), len(seen)
        total, change = self.count + count, mean - self.mean
        self.var = (self.var * self.count + var * count + change**2 * self.count * count / total) / total
        self.mean, self.count = self.mean + change * count / total, total

    def round(self, observe=None):
        """Practise, then improve the policy. Returns the average reward, from 0 to 1."""
        self._learn_scales(look(self.plant, self.practice.state))
        seen, actions, rewards, values, ends, chances = [], [], [], [], [], []
        raw = []
        for _ in range(STEPS):
            raw.append(look(self.plant, self.practice.state))
            x = self._see(self.practice.state)
            middle, value = self.actor(x), self.critic(x)[:, 0]
            action = middle + np.exp(self.spread) * self.rng.standard_normal(middle.shape)
            reward, failed, late, ended = self.practice.step(action)
            if observe is not None:
                # ended still holds the terminal pose, before Practice resets the copy.
                inputs = np.clip(action[0], -1, 1) * self.plant.limits
                if not observe(ended[:, 0], inputs, bool(failed[0]), bool(late[0])):
                    return None  # discard an interrupted, incomplete rollout
            if late.any():  # it could have gone on, so count what was still to come
                reward = reward + GAMMA * late * self.critic(self._see(ended))[:, 0]
            seen.append(x)
            actions.append(action)
            rewards.append(reward)
            values.append(value)
            ends.append(failed | late)
            chances.append(self._chance(middle, action))
        values.append(self.critic(self._see(self.practice.state))[:, 0])
        good = np.mean([np.minimum(r, 1) for r in rewards])

        # How much better each action turned out than the critic expected.
        better, running = np.zeros((STEPS, self.copies)), 0.0
        for t in reversed(range(STEPS)):
            on = 1.0 - ends[t]
            surprise = rewards[t] + GAMMA * on * values[t + 1] - values[t]
            running = surprise + GAMMA * LAMBDA * on * running
            better[t] = running
        wanted = (better + np.array(values[:-1])).ravel().astype(np.float32)
        better = ((better - better.mean()) / (better.std() + 1e-8)).ravel().astype(np.float32)
        seen, chances = np.concatenate(seen), np.concatenate(chances)
        actions = np.concatenate(actions).astype(np.float32)

        size = len(seen) // 8
        for _ in range(4):
            order = self.rng.permutation(len(seen))
            for part in order.reshape(8, size):
                self._improve(seen[part], actions[part], chances[part], better[part], wanted[part])
        kl = float(np.mean(chances - self._chance(self.actor(seen), actions)))
        self.rate = float(np.clip(self.rate * (0.67 if kl > 2 * WANTED_KL else 1.5 if kl < WANTED_KL / 2 else 1), 1e-5, 2e-3))
        self._learn_scales(np.concatenate(raw[1:]))
        self.steps += STEPS * self.copies
        return float(good)

    def _chance(self, middle, action):
        """Log of how likely an action was."""
        away = (action - middle) / np.exp(self.spread)
        return -0.5 * (away**2).sum(axis=1) - self.spread.sum()

    def _improve(self, x, action, chance, better, wanted):
        middle = self.actor(x)
        away = (action - middle) / np.exp(self.spread)
        ratio = np.exp(np.clip(self._chance(middle, action) - chance, -20, 20))
        # PPO: follow the improvement, but not once the odds have already changed enough.
        stop = ((ratio > 1 + CLIP) & (better > 0)) | ((ratio < 1 - CLIP) & (better < 0))
        pull = (-better * ratio * ~stop / len(x))[:, None]
        slopes = self.actor.slopes((pull * away / np.exp(self.spread)).astype(np.float32))
        # The last term rewards keeping some variation, so that it does not stop exploring.
        spread = (pull * (away**2 - 1)).sum(axis=0) - 0.002
        self.adam.step([*slopes, spread.astype(np.float32)], self.rate)
        np.clip(self.spread, np.log(0.05), np.log(1.0), out=self.spread)
        miss = self.critic(x)[:, 0] - wanted
        self.critic_adam.step(self.critic.slopes((miss / len(x))[:, None]), self.rate)

    def policy(self):
        return Policy(self.plant, self.actor.weights, self.mean, self.var)

    def test(self, copies=64):
        """The share of fresh tries that last 10 s without failing, with no random variation,
        and their average reward over the last 2 s."""
        policy = self.policy()
        practice = Practice(self.plant, self.task, copies, np.random.default_rng(123))
        practice.age[:] = -1  # nobody runs out of time during the test
        alive, late_reward = np.ones(copies, dtype=bool), np.zeros(copies)
        for t in range(TRY):
            reward, failed, _, _ = practice.step(policy(practice.state))
            alive &= ~failed
            if t >= TRY - 100:
                late_reward += reward / 100
        return float(alive.mean()), float((late_reward * alive).mean())


class Policy:
    """A trained network and the scales it was trained with."""

    def __init__(self, plant, weights, mean, var):
        self.plant, self.mean, self.var = plant, mean, var
        self.network = Network([1, 1], np.random.default_rng(0))
        self.network.weights = [w.copy() for w in weights]

    def __call__(self, state):
        """Actions from -1 to 1 for states shaped (n, count)."""
        x = np.clip((look(self.plant, state) - self.mean) / np.sqrt(self.var + 1e-8), -10, 10)
        return np.clip(self.network(x.astype(np.float32)), -1, 1)

    def save(self, path, **notes):
        """Written beside the old file and then swapped in, so a reader never sees half a file."""
        path = Path(path)
        path.parent.mkdir(exist_ok=True)
        part = path.with_suffix(".part.npz")
        weights = {f"w{i}": w for i, w in enumerate(self.network.weights)}
        np.savez(part, mean=self.mean, var=self.var, **weights, **notes)
        for attempt in range(20):
            try:
                os.replace(part, path)
                return
            except PermissionError:  # Windows: somebody is reading the old file just now
                time.sleep(0.05)
        raise PermissionError(f"Could not replace {path}")

    @classmethod
    def load(cls, plant, path):
        with np.load(path) as saved:
            weights = [saved[f"w{i}"] for i in range(sum(k[0] == "w" for k in saved.files))]
            policy = cls(plant, weights, saved["mean"], saved["var"])
        if len(policy.mean) != look(plant, np.zeros((len(plant.states), 1))).shape[1]:
            raise ValueError("The saved policy was trained for a different system.")
        return policy


class Learned(Law):
    """Control by a trained policy."""

    def __init__(self, plant, policy):
        self.plant, self.policy = plant, policy
        self.reset()

    def reset(self) -> None:
        self._count = 0
        self._held = np.zeros(len(self.plant.limits))

    def push(self, state, goal):
        if self._count % HOLD == 0:
            action = self.policy(self.plant.wrap(state - goal)[:, None])[0]
            self._held = action * self.plant.limits
        self._count += 1
        return self._held


def saved_score(plant, path):
    """The test result of the policy saved at a path, or -1 if there is none that fits."""
    try:
        Policy.load(plant, path)
        with np.load(path) as saved:
            return float(saved["survived"] + saved["reward"])
    except (OSError, KeyError, ValueError):
        return -1.0


def train(plant, task, path, minutes, report=print, stopped=lambda: False, seed=0, observe=None, preview=None):
    """Practise from nothing for a time limit, saving the best policy. Can be stopped at any moment.

    A policy that is already saved is only replaced by one that does better in the same test.

    report is called about once a second with a dict describing the progress.
    """
    trainer = Trainer(plant, task, seed)
    began = said = tested = time.perf_counter()
    best, survived, scores = saved_score(plant, path), 0.0, []
    first = True
    recent = []
    while True:
        score = trainer.round(observe)
        if score is None:
            return
        recent.append(score)
        if preview is not None:
            preview(trainer.actor.weights, trainer.mean, trainer.var)
        now = time.perf_counter()
        done = now - began >= minutes * 60 or stopped()
        if now - tested > 10 or done or first:
            first = False
            survived, reward = trainer.test()
            tested = time.perf_counter()
            if survived + reward > best:
                best = survived + reward
                trainer.policy().save(path, task=task, steps=trainer.steps, survived=survived, reward=reward)
        if now - said > 1 or done or not scores:
            said = now
            scores.append(round(float(np.mean(recent)), 4))
            recent = []
            report({
                "task": task, "elapsed": round(now - began, 1), "minutes": minutes,
                "steps": trainer.steps, "scores": scores[:: max(1, len(scores) // 200)],
                "survived": round(survived, 3),
            })  # fmt: skip
        if done:
            return
