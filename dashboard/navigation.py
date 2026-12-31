"""Planar range sensors and steering for the two floor robots. Distances are metres."""

import numpy as np

RADIUS = 0.105
DEFAULT = np.array([0.72, 0.11, 1.5, 0.85])  # cruise, clearance, braking, prediction seconds
SCENARIOS = ("static", "crossing", "sudden")


def steering_params(values):
    """Older policies predate the motion prediction horizon."""
    return np.append(values, DEFAULT[3]) if len(values) == 3 else values

# One of each density per candidate. The manual map remains independent.
DENSITIES = ((1, 2), (3, 4), (5, 7))


def random_course(rng, body, density, scenario="static"):
    """Reserve a collision-free two-leg path without giving it to the controller."""
    angle = rng.uniform(-np.pi, np.pi)
    forward = np.array([np.cos(angle), np.sin(angle)])
    side = rng.choice([-1, 1]) * np.array([-forward[1], forward[0]])
    length = rng.uniform(1.15, 1.7)
    goal = length * forward
    bend = goal / 2 + side * rng.uniform(0.68, 0.88)
    starts = np.array([np.zeros(2), bend])
    legs = np.array([bend, goal - bend])
    lengths2 = (legs**2).sum(axis=1)
    clearance = body + RADIUS + 0.09
    low, high = DENSITIES[density]
    count = rng.integers(low, high + 1)
    posts = []
    # Most courses force a detour. Sometimes leave a direct approach open.
    if scenario != "static":
        # The first slot belongs to the dynamic obstacle. Keep its lane clear.
        count -= 1
    elif density or rng.random() < 0.5:
        posts.append(goal / 2 + forward * rng.uniform(-0.065, 0.065) - side * rng.uniform(0.04, 0.17))
    for point in rng.uniform(-1.8, 1.8, (128, 2)):
        if len(posts) == count:
            break
        if scenario != "static" and -0.15 < point @ forward < length + 0.15 and abs(point @ side) < 0.96:
            continue
        if min(np.linalg.norm(point), np.linalg.norm(point - goal)) < 0.55:
            continue
        if any(np.linalg.norm(point - other) < 0.36 for other in posts):
            continue
        offsets = point - starts
        t = np.clip((offsets * legs).sum(axis=1) / lengths2, 0, 1)
        if np.linalg.norm(offsets - t[:, None] * legs, axis=1).min() >= clearance:
            posts.append(point)
    if len(posts) != count:
        raise RuntimeError("Could not place the requested obstacle count.")
    return goal, np.array(posts), bend


def scan(origin, angles, obstacles, reach):
    """Nearest positive intersection of each ray with a circular post."""
    rays = np.column_stack((np.cos(angles), np.sin(angles)))
    offsets = np.asarray(obstacles).reshape(-1, 2) - origin
    along = rays @ offsets.T
    disc = RADIUS**2 - (offsets**2).sum(axis=1) + along**2
    near = along - np.sqrt(np.maximum(0, disc))
    ranges = np.where((disc >= 0) & (near >= 0), near, reach).min(axis=1, initial=reach)
    return rays, ranges


class Navigator:
    def __init__(self, vehicle):
        self.vehicle = vehicle
        self.body = 0.105 if vehicle else 0.19
        self.reach = 0.8 if vehicle else 2.5
        self.angles = (np.deg2rad(np.arange(-60, 61, 5)) if vehicle
                       else np.deg2rad(np.arange(0, 360, 3)))
        self.params = DEFAULT.copy()
        self.configure([1.2, 0], [[0.6, 0]])

    def configure(self, goal, obstacles, scenario="static", rng=None):
        target = np.asarray(goal, dtype=float)
        posts = np.asarray(obstacles, dtype=float)
        if not posts.size:
            posts = np.empty((0, 2))
        if (target.shape != (2,) or posts.ndim != 2 or posts.shape[1] != 2 or len(posts) > 12
                or not np.all(np.abs(target) <= 2) or not np.all(np.abs(posts) <= 2)):
            raise ValueError("Use a target and up to 12 posts within ±2 metres.")
        if scenario not in SCENARIOS or (scenario != "static" and len(posts) >= 12):
            raise ValueError("Dynamic courses need one free obstacle slot.")
        self.goal, self.fixed, self.scenario = target, posts, scenario
        self.rng = rng if rng is not None else np.random.default_rng()
        self.reset()

    def reset(self):
        self.memory = []
        self.velocities = []
        self.posts = self.fixed.copy()
        self.triggered = None
        if self.scenario != "static":
            self.trigger = self.rng.uniform(0.09, 0.19)
            self.gap = self.rng.uniform(0.50, 0.61) if self.vehicle else self.rng.uniform(0.57, 0.66)
            self.direction = self.rng.choice([-1, 1])
            self.duration = self.rng.uniform(3.2, 5.0) if self.vehicle else self.rng.uniform(2.1, 3.2)
        self.side = 0
        self.yielding = False
        self.next_scan = 0
        self.status = "Scanning"
        self.points = []
        self.nearest = self.reach
        self.contact = False
        self.distance = float(np.linalg.norm(self.goal))

    def move_obstacles(self, now, position, velocity):
        """World update only. The steering policy receives range returns, never this schedule."""
        if self.scenario == "static":
            return
        if self.triggered is None:
            speed = np.linalg.norm(velocity)
            if speed < 0.065 or np.linalg.norm(position) < self.trigger:
                return
            forward = velocity / speed
            if forward @ (self.goal - position) < max(0.75, 0.92 * np.linalg.norm(self.goal - position)):
                return
            side = np.array([-forward[1], forward[0]]) * self.direction
            # Only spawn in front of a moving robot, away from the goal and other posts.
            available = (self.goal - position) @ forward - self.body - RADIUS - 0.13
            for gap in (self.gap, min(self.gap, available - 0.001), self.gap - 0.08):
                if gap < self.body + RADIUS + 0.18:
                    continue
                centre = position + gap * forward
                if abs((centre - self.goal) @ forward) < self.body + RADIUS + 0.13:
                    continue
                lane = side * (0.67 if self.scenario == "crossing" else 0)
                if np.any(np.abs(centre) + np.abs(lane) > 1.89):
                    continue
                near = centre + np.clip((self.fixed - centre) @ side, -np.linalg.norm(lane), np.linalg.norm(lane))[:, None] * side
                if np.any(np.linalg.norm(self.fixed - near, axis=1) < 2 * RADIUS + 0.04):
                    continue
                self.triggered, self.centre, self.lane = now, centre, lane
                break
            else:
                return
        phase = min(1.0, (now - self.triggered) / self.duration)
        point = self.centre + (1 - 2 * phase) * self.lane
        self.posts = np.vstack((self.fixed, point))

    def sense(self, position, yaw):
        rays, ranges = scan(position, self.angles + yaw, self.posts, self.reach)
        self.nearest = float(ranges.min())
        self.points = (position + rays * ranges[:, None]).round(4).tolist()
        old, speeds = self.memory, self.velocities
        self.memory, self.velocities = [], []
        matched = set()
        new_close = False
        # Estimate post centres from local minima, using only returns and known post size.
        for i in np.flatnonzero(ranges < self.reach):
            if ranges[i] > min(ranges[i - 1] if i or not self.vehicle else self.reach,
                               ranges[(i + 1) % len(ranges)] if i + 1 < len(ranges) or not self.vehicle else self.reach):
                continue
            centre = position + rays[i] * (ranges[i] + RADIUS)
            # Two hits define a chord. Fit the far centre so turning the IR head
            # past a static post does not look like sideways obstacle motion.
            for k in (i - 1, i + 1):
                if self.vehicle and not 0 <= k < len(ranges):
                    continue
                k %= len(ranges)
                if ranges[k] >= self.reach:
                    continue
                hit = rays[i] * ranges[i]
                chord = rays[k] * ranges[k] - hit
                length = np.linalg.norm(chord)
                if not 0 < length < RADIUS * 1.5:
                    continue
                middle = hit + chord / 2
                normal = np.array([-chord[1], chord[0]]) / length
                centre = position + middle + normal * np.sign(normal @ middle) * np.sqrt(RADIUS**2 - length**2 / 4)
                break
            if any(np.linalg.norm(centre - other) <= RADIUS for other in self.memory):
                continue
            self.memory.append(centre)
            matches = [(np.linalg.norm(centre - pt), j) for j, pt in enumerate(old) if j not in matched]
            distance, j = min(matches, default=(np.inf, -1))
            if distance < RADIUS:
                matched.add(j)
                self.velocities.append(0.75 * speeds[j] + 0.25 * (centre - old[j]) / PERIOD)
            else:
                self.velocities.append(np.zeros(2))
                new_close |= bool(ranges[i] < 0.60 and rays[i] @ (self.goal - position) > 0)
        # Retain unseen static posts outside the IR field, clear vacated visible cells.
        for j, pt in enumerate(old):
            if j in matched:
                continue
            offset = pt - position
            length = np.linalg.norm(offset)
            ray = np.argmax(rays @ offset)
            visible = rays[ray] @ offset > length * 0.998 and ranges[ray] >= length - RADIUS
            if not visible and np.linalg.norm(speeds[j]) < 0.12:
                self.memory.append(pt)
                self.velocities.append(np.zeros(2))
        return new_close

    def steer(self, position, yaw):
        cruise, margin, brake, horizon_s = self.params
        delta = self.goal - position
        angle = np.arctan2(delta[1], delta[0])
        # Select the smallest clear turn, keeping the same side around a post.
        turns = np.deg2rad(np.arange(-110, 111, 2))
        headings = angle + turns
        directions = np.column_stack((np.cos(headings), np.sin(headings)))
        obstacles = np.asarray(self.memory).reshape(-1, 2) - position
        velocity = np.asarray(self.velocities).reshape(-1, 2)
        moving = np.linalg.norm(velocity, axis=1) > 0.13
        if moving.any():
            # Predict the swept path from consecutive sensor scans.
            future = obstacles[moving] + velocity[moving] * horizon_s
            obstacles = np.vstack((obstacles, (obstacles[moving] + future) / 2, future))
        ahead = directions @ obstacles.T
        horizon = min(self.distance, 0.95)
        closest = np.clip(ahead, 0, horizon)
        miss2 = (obstacles**2).sum(axis=1) - 2 * closest * ahead + closest**2
        clearance = self.body + RADIUS + margin
        blocked = ((ahead > 0) & (miss2 < clearance**2)).any(axis=1)
        costs = np.abs(turns) + (turns * self.side < 0) * 0.85
        costs[blocked] = np.inf
        if blocked.all():
            self.status = "Blocked"
            return np.zeros(2)
        choice = np.argmin(costs)
        if turns[choice]:
            self.side = np.sign(turns[choice])
        else:
            self.side = 0
        self.status = "Avoiding" if self.side else "Approaching"
        speed = min(cruise, brake * self.distance / (0.2 if self.vehicle else 0.5))
        if self.vehicle:
            error = (headings[choice] - yaw + np.pi) % (2 * np.pi) - np.pi
            return np.array([-np.clip(1.6 * error, -1, 1), speed * max(0, 1 - abs(error) / 0.65)])
        return directions[choice] * speed

    def update(self, view):
        data = view.data
        if data.time + 1e-8 < self.next_scan:
            return
        self.next_scan = data.time + 0.04
        state = view.true_plant.read(view.model, data)
        position = data.qpos[:2] if self.vehicle else state[:2]
        yaw = state[2] if self.vehicle else 0
        self.distance = float(np.linalg.norm(self.goal - position))
        velocity = state[3] * np.array([np.cos(yaw), np.sin(yaw)]) if self.vehicle else state[4:6]
        self.move_obstacles(data.time, position, velocity)
        new_close = self.sense(position, yaw)
        # Yield when a tracked object is about to cross the route. Continue when it clears.
        forward = (self.goal - position) / max(self.distance, 1e-8)
        across = np.array([-forward[1], forward[0]])
        yielding = False
        for point, speed in zip(self.memory, self.velocities):
            relative = point - position
            lateral, drift = relative @ across, speed @ across
            if 0 < relative @ forward < min(self.distance, 1.05) and abs(drift) > 0.12:
                limit = self.body + RADIUS + 0.14
                if abs(lateral) < limit or (lateral * drift < 0 and abs(lateral) < limit + abs(drift) * self.params[3]):
                    yielding = True
        if not self.vehicle and (new_close or (yielding and not self.yielding)):
            view._gone[:] = position - 0.12 * state[4:6]
            view._going[:] = 0
        self.yielding = yielding
        # The simulator judges collisions independently of what the sensor saw.
        self.contact |= bool((np.linalg.norm(self.posts - position, axis=1) <= self.body + RADIUS).any())
        lean = abs(state[1]) if self.vehicle else np.linalg.norm(state[2:4])
        view.stick = np.zeros(2)
        if self.contact:
            self.status = "Collision"
        elif lean > np.deg2rad(35):
            self.status = "Fell"
        elif self.distance <= 0.075:
            self.status = "Reached"
        elif yielding:
            self.status = "Yielding"
        else:
            view.stick = self.steer(position, yaw)

    def frame(self, position):
        return dict(goal=self.goal.tolist(), posts=self.posts.tolist(), radius=RADIUS,
                    scenario=self.scenario, triggered=self.triggered is not None,
                    origin=position.tolist(), points=self.points, nearest=self.nearest, reach=self.reach,
                    distance=self.distance, status=self.status)

PERIOD = 0.04
LIMIT = 450


class Trial:
    """One MuJoCo rollout, also used for the independent policy preview."""

    def __init__(self, system):
        from systems import Session
        self.session = Session(system)
        self.session.handle(dict(type="controller", id="navigate"))
        self.nav = self.session.system.navigator
        self.rng = np.random.default_rng()
        self.densities = []
        self.done = True

    def step(self, params):
        if self.done:
            if not self.densities:
                self.densities = self.rng.permutation(len(DENSITIES)).tolist()
                self.scenarios = self.rng.permutation(SCENARIOS).tolist()
            scenario = self.scenarios.pop()
            goal, posts, _ = random_course(self.rng, self.nav.body, self.densities.pop(), scenario)
            self.nav.configure(goal, posts, scenario, self.rng)
            self.session.reset()
            self.count = self.held = 0
        self.nav.params = params
        self.session._step(round(PERIOD / self.session.system.model.opt.timestep))
        self.count += 1
        self.held = self.held + 1 if self.nav.status == "Reached" else 0
        success = self.held >= 12
        self.done = success or self.count >= LIMIT or self.nav.status in ("Fell", "Collision")
        return self.done and not success, success


def optimise(system, path, minutes, report, stopped, observe):
    """Compare each candidate with a freshly measured baseline across all densities."""
    import time
    rng = np.random.default_rng()
    trial = Trial(system)
    best, best_score, rate = DEFAULT.copy(), -1, 0.0
    if path.exists():
        with np.load(path) as saved:
            best, best_score, rate = steering_params(saved["params"]), float(saved["reward"]), float(saved["survived"])
    params = best.copy()
    baseline = True
    steps, history, batch, wins = 0, [], [], 0
    began = last = time.perf_counter()
    while not stopped():
        failed, success = trial.step(params)
        steps += 1
        if not observe(trial.session, params, failed, success):
            return
        now = time.perf_counter()
        if trial.done:
            progress = max(0.0, 1 - trial.nav.distance / np.linalg.norm(trial.nav.goal))
            score = 0.7 + 0.3 * (1 - trial.count / LIMIT) if success else 0.25 * progress
            if trial.nav.status in ("Collision", "Fell"):
                score = 0.0
            history.append(float(score))
            batch.append(score)
            wins += int(success)
            if len(batch) == len(DENSITIES):
                average = float(np.mean(batch))
                # Re-test the incumbent so a lucky set of easy layouts cannot lock it in.
                improved = not baseline and average > best_score
                if baseline or improved:
                    best, best_score, rate = params.copy(), average, wins / len(batch)
                if not path.exists() or improved:
                    path.parent.mkdir(parents=True, exist_ok=True)
                    temp = path.with_suffix(".tmp.npz")
                    np.savez(temp, params=best, reward=average, survived=rate, steps=steps)
                    temp.replace(path)
                batch, wins = [], 0
                baseline = not baseline
                params = best.copy()
                if not baseline:
                    params = np.clip(best + rng.normal(0, [0.14, 0.035, 0.32, 0.22]),
                                     [0.55, 0.055, 0.65, 0.25], [1, 0.2, 2.2, 1.6])
        if now - last >= 1 or trial.done or now - began >= minutes * 60:
            report(dict(steps=steps, elapsed=round(now - began, 1), survived=rate, scores=history[-200:]))
            last = now
        if now - began >= minutes * 60:
            return
