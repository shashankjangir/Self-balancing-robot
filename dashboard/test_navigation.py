"""Exercise the sensor geometry and full closed-loop navigation in MuJoCo."""

import numpy as np
import pytest

from systems import Session
from navigation import Navigator, RADIUS, scan


def test_range_and_blind_spot():
    _, readings = scan(np.zeros(2), np.array([0, np.pi]), [[0.6, 0], [0.4, 0]], 0.8)
    np.testing.assert_allclose(readings, [0.4 - RADIUS, 0.8])
    for vehicle in [True, False]:
        nav = Navigator(vehicle)
        nav.configure([1, 0], [[-0.6, 0]])
        nav.sense(np.zeros(2), 0)
        assert nav.nearest == pytest.approx(0.8 if vehicle else 0.6 - RADIUS)


@pytest.mark.parametrize("system", ["two-wheel-robot", "ballbot"])
def test_detour_and_hold(system):
    session = Session(system)
    session.handle(dict(type="controller", id="navigate"))
    session.handle(dict(type="course", goal=[1.15, 0.25], posts=[[0.55, 0.12]]))
    session.handle(dict(type="run", running=True))
    nav = session.system.navigator
    avoided = False
    for _ in range(320):
        session.advance(0.05)
        avoided |= nav.status == "Avoiding"
        assert nav.status not in ("Collision", "Fell")
    assert avoided and nav.status == "Reached"
    assert session.frame()["navigation"]["distance"] <= 0.075
    session.handle(dict(type="controller", id="lqr"))
    assert "navigation" not in session.frame()


def test_course_validation():
    session = Session("ballbot")
    for point in [[3, 0], [0, float("nan")], [0]]:
        with pytest.raises(ValueError):
            session.handle(dict(type="course", goal=point, posts=[]))

@pytest.mark.parametrize("system", ["two-wheel-robot", "ballbot"])
def test_new_obstacle_while_rolling(system):
    robot = Session(system)
    robot.handle(dict(type="course", goal=[1.2, 0], posts=[]))
    robot.handle(dict(type="controller", id="navigate"))
    robot.handle(dict(type="run", running=True))
    for i in range(350):
        if i == 26:
            robot.handle(dict(type="course", goal=[1.2, 0], posts=[[.77, .02]]))
        robot.advance(.05)
        assert robot.system.navigator.status not in ("Collision", "Fell")
    assert robot.system.navigator.status == "Reached"


@pytest.mark.parametrize("vehicle", [True, False])
def test_random_courses_are_varied_and_have_a_clear_route(vehicle):
    from navigation import DENSITIES, random_course

    nav = Navigator(vehicle)
    rng = np.random.default_rng(918)
    targets, layouts, quadrants = set(), set(), set()
    for i in range(600):
        density = i % len(DENSITIES)
        goal, posts, bend = random_course(rng, nav.body, density)
        nav.configure(goal, posts)
        low, high = DENSITIES[density]
        assert low <= len(posts) <= high
        assert 1.15 <= np.linalg.norm(goal) <= 1.7
        assert np.max(np.abs(posts)) + RADIUS <= 2
        assert np.min(np.linalg.norm(posts, axis=1)) > 0.5
        assert np.min(np.linalg.norm(posts - goal, axis=1)) > 0.5
        distances = np.linalg.norm(posts[:, None] - posts, axis=2)
        assert np.all(distances + np.eye(len(posts)) >= 0.36 - 1e-9)
        for a, b in ((np.zeros(2), bend), (bend, goal)):
            along = np.clip((posts - a) @ (b - a) / np.dot(b - a, b - a), 0, 1)
            near = a + along[:, None] * (b - a)
            assert np.min(np.linalg.norm(posts - near, axis=1)) >= nav.body + RADIUS + 0.09
        targets.add(tuple(goal))
        layouts.add(posts.tobytes())
        quadrants.add(tuple(goal > 0))
    assert len(targets) == len(layouts) == 600
    assert len(quadrants) == 4


@pytest.mark.parametrize("system", ["two-wheel-robot", "ballbot"])
@pytest.mark.parametrize("scenario", ["crossing", "sudden"])
def test_sensor_reaction_in_simulator(system, scenario):
    robot = Session(system)
    robot.handle(dict(type="controller", id="navigate"))
    nav = robot.system.navigator
    nav.configure([1.3, 0], [], scenario, np.random.default_rng(1))
    robot.handle(dict(type="run", running=True))
    assert not nav.posts.size
    seen = []
    statuses = set()
    for _ in range(450):
        robot.advance(.04)
        statuses.add(nav.status)
        if nav.triggered is not None:
            seen.append(nav.posts[-1].copy())
        assert not nav.contact and nav.status != "Fell"
        if nav.status == "Reached":
            break
    assert nav.status == "Reached" and len(seen) > 1
    if scenario == "crossing":
        assert "Yielding" in statuses
        assert np.linalg.norm(seen[-1] - seen[0]) > 1
    else:
        assert "Avoiding" in statuses
        np.testing.assert_allclose(seen[0], seen[-1])
    robot.reset()
    assert nav.triggered is None and not nav.posts.size and not nav.memory


def test_dynamic_obstacles_stay_clear_at_spawn():
    from navigation import random_course

    rng = np.random.default_rng(44)
    for vehicle in (True, False):
        nav = Navigator(vehicle)
        for mode in ("crossing", "sudden"):
            for i in range(150):
                goal, posts, _ = random_course(rng, nav.body, i % 3, mode)
                nav.configure(goal, posts, mode, rng)
                direction = goal / np.linalg.norm(goal)
                nav.move_obstacles(1, direction * .2, np.zeros(2))
                assert nav.triggered is None
                nav.move_obstacles(2, direction * .2, direction * .2)
                assert nav.triggered is not None
                for t in (2, 2 + nav.duration / 2, 2 + nav.duration):
                    nav.move_obstacles(t, direction * .2, direction * .2)
                    post = nav.posts[-1]
                    assert np.linalg.norm(post - goal) > nav.body + RADIUS
                    assert np.linalg.norm(post - direction * .2) > nav.body + RADIUS
                    assert (np.linalg.norm(nav.fixed - post, axis=1) > 2 * RADIUS).all()
