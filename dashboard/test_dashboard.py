"""Checks the dashboard's simulation sessions and server, without a browser."""

import asyncio
import json
import time

import numpy as np
import pytest
from websockets.asyncio.client import connect
from websockets.exceptions import InvalidStatus

import server
from systems import SYSTEMS, Session


@pytest.fixture
def session():
    return Session("cart-pendulum")


def test_starts_paused_at_the_start_pose(session):
    session.advance(1)
    frame = session.frame()
    assert frame["time"] == 0 and not frame["running"]
    assert frame["readings"]["angle"] == pytest.approx(1)


def test_run_speed_and_step(session):
    session.handle({"type": "run", "running": True})
    for _ in range(10):
        session.advance(0.05)
    assert session.frame()["time"] == pytest.approx(0.5, abs=0.002)
    session.handle({"type": "speed", "value": 0.1})
    for _ in range(10):
        session.advance(0.05)
    assert session.frame()["time"] == pytest.approx(0.55, abs=0.002)
    session.handle({"type": "step"})
    assert not session.running
    assert session.frame()["time"] == pytest.approx(0.56, abs=0.002)


def test_force_moves_the_cart_its_own_way(session):
    for force in (-5, 5):
        session.handle({"type": "drive", "id": "force", "value": force})
        session.handle({"type": "reset"})
        session.handle({"type": "step"})
        assert np.sign(session.frame()["readings"]["position"]) == np.sign(force)
        assert session.frame()["readings"]["force"] == force


def test_start_pose_resets_the_run(session):
    session.handle({"type": "run", "running": True})
    session.advance(0.1)
    session.handle({"type": "start", "id": "angle", "value": -30})
    frame = session.frame()
    assert frame["time"] == 0 and not frame["running"]
    assert frame["readings"]["angle"] == pytest.approx(-30)


def test_values_are_limited_and_bad_ones_refused(session):
    session.handle({"type": "drive", "id": "force", "value": 999})
    assert session.drives["force"] == 10
    for bad in (
        {"type": "drive", "id": "force", "value": float("nan")},
        {"type": "drive", "id": "force", "value": "5"},
        {"type": "drive", "id": "force", "value": True},
        {"type": "param", "id": "nope", "value": 1},
        {"type": "speed", "value": 50},
        {"type": "nope"},
        [],
    ):
        with pytest.raises(ValueError):
            session.handle(bad)


def test_survives_the_most_extreme_settings(session):
    for control in session.system.params:
        extreme = control.max if control.id in ("gravity", "pole_length") else control.min
        session.handle({"type": "param", "id": control.id, "value": extreme})
    session.handle({"type": "run", "running": True})
    for i in range(100):
        session.handle({"type": "drive", "id": "force", "value": 10 if i // 10 % 2 else -10})
        session.advance(0.05)
        assert abs(session.frame()["readings"]["position"]) < 1.2


def run(session, seconds):
    session.handle({"type": "run", "running": True})
    for _ in range(round(seconds / 0.05)):
        session.advance(0.05)
    return session.frame()["readings"]


def test_pid_balances_and_recovers_from_a_push(session):
    session.handle({"type": "controller", "id": "pid"})
    session.handle({"type": "start", "id": "angle", "value": 10})
    assert abs(run(session, 4)["angle"]) < 1
    session.handle({"type": "drive", "id": "force", "value": 5})
    assert abs(run(session, 0.3)["angle"]) > 1
    session.handle({"type": "drive", "id": "force", "value": 0})
    after = run(session, 10)
    assert abs(after["angle"]) < 1 and abs(after["position"]) < 0.05


def test_dashboard_pid_matches_the_lesson(session):
    from pid import Pid
    from trials import simulate

    session.handle({"type": "controller", "id": "pid"})
    session.handle({"type": "start", "id": "angle", "value": 10})
    run(session, 1)
    step = round(session.system.data.time / 0.001)
    _, states, _ = simulate(Pid(), 10, 1.1)
    np.testing.assert_allclose(session.system.data.qpos, states[step, :2], atol=1e-9)


def test_gains_and_switching_off_take_effect(session):
    with pytest.raises(ValueError):  # no controller is on, so there is no such setting
        session.handle({"type": "setting", "id": "angle_p", "value": 1})
    with pytest.raises(ValueError):
        session.handle({"type": "controller", "id": "nope"})
    session.handle({"type": "controller", "id": "pid"})
    for gain in ("angle_p", "angle_d"):
        session.handle({"type": "setting", "id": gain, "value": 0})
    assert abs(run(session, 2)["angle"]) > 30
    session.handle({"type": "controller", "id": None})
    assert session.frame()["readings"]["force"] == 0


def choose(session, controller, angle, noisy=False):
    session.handle({"type": "controller", "id": controller})
    session.handle({"type": "start", "id": "angle", "value": angle})
    if noisy:  # the noise of lesson 4
        session.handle({"type": "sensor", "id": "angle", "value": 0.5})
        session.handle({"type": "sensor", "id": "position", "value": 2})


def largest_lean(session, seconds):
    """The furthest the pole gets from upright while running, in degrees."""
    return max(abs(run(session, 0.05)["angle"]) for _ in range(round(seconds / 0.05)))


@pytest.mark.parametrize("controller, noisy", [("lqr", False), ("mpc", False), ("lqr-kalman", True)])
def test_recovers_and_holds_the_cart(session, controller, noisy):
    choose(session, controller, 10, noisy)
    run(session, 3)
    assert largest_lean(session, 7) < 1
    choose(session, controller, 1, noisy)
    assert max(abs(run(session, 0.05)["position"]) for _ in range(600)) < 0.05


def test_noise_defeats_lqr_without_the_filter(session):
    choose(session, "lqr", 10, noisy=True)
    run(session, 3)
    assert largest_lean(session, 7) > 1


@pytest.mark.parametrize("controller", ["energy", "planned"])
def test_swings_up_and_again_after_being_knocked_over(session, controller):
    choose(session, controller, 180)
    run(session, 10)
    assert largest_lean(session, 5) < 1
    session.handle({"type": "drive", "id": "force", "value": 10})
    assert largest_lean(session, 1) > 90
    session.handle({"type": "drive", "id": "force", "value": 0})
    run(session, 20)
    assert largest_lean(session, 5) < 1


@pytest.mark.parametrize(
    "controller, angle, noisy",
    [
        ("lqr", 10, False),
        ("lqr-kalman", 10, True),
        ("mpc", 10, False),
        ("energy", 180, False),
        ("planned", 180, False),
    ],
)
def test_dashboard_matches_the_lessons(session, controller, angle, noisy):
    from trials import EXACT, Noise, simulate

    choose(session, controller, angle, noisy)
    run(session, 4)
    step = round(session.system.data.time / 0.001)
    fresh = session.system.make_controller(controller)
    _, states, _ = simulate(fresh, angle, 4.1, noise=Noise() if noisy else EXACT)
    np.testing.assert_allclose(session.system.data.qpos, states[step, :2], atol=1e-6)


@pytest.mark.parametrize(
    "controller, setting",
    [(c.id, s) for c in SYSTEMS["cart-pendulum"][1].designed for s in c.settings],
    ids=lambda value: getattr(value, "id", value),
)
def test_every_setting_changes_the_motion(controller, setting):
    ends = []
    for value in (setting.min, setting.max):
        session = Session("cart-pendulum")
        choose(session, controller, 10, noisy=True)
        session.handle({"type": "setting", "id": setting.id, "value": value})
        run(session, 0.5)
        ends.append(session.system.data.qpos.copy())
    assert not np.allclose(ends[0], ends[1])


def test_sensor_noise_repeats_after_a_reset(session):
    choose(session, "lqr-kalman", 10, noisy=True)
    first = run(session, 1)
    session.handle({"type": "reset"})
    assert run(session, 1) == first
    session.handle({"type": "sensor", "id": "angle", "value": 0})
    session.handle({"type": "reset"})
    assert run(session, 1) != first


async def next_message(ws, kind):
    while True:
        message = json.loads(await asyncio.wait_for(ws.recv(), 5))
        if message["type"] == kind:
            return message


def test_server_streams_in_real_time():
    async def check():
        async with server.start(0) as running:
            port = running.sockets[0].getsockname()[1]
            async with connect(f"ws://127.0.0.1:{port}/ws", origin="http://localhost:5173") as ws:
                listed = (await next_message(ws, "systems"))["systems"]
                first = {"id": "cart-pendulum", "name": "Cart pendulum", "ready": True}
                assert first.items() <= {k: listed[0][k] for k in first}.items()
                assert len(listed) == len(SYSTEMS) == 6

                await ws.send(json.dumps({"type": "open", "system": "nope"}))
                assert "not built" in (await next_message(ws, "error"))["message"]

                await ws.send(json.dumps({"type": "open", "system": "cart-pendulum"}))
                await next_message(ws, "scene")
                await next_message(ws, "frame")
                await ws.send('{"type": "seen"}')
                await ws.send(json.dumps({"type": "run", "running": True}))
                began, frames, latest = time.perf_counter(), 0, 0.0
                while time.perf_counter() - began < 2:
                    latest = (await next_message(ws, "frame"))["time"]
                    await ws.send('{"type": "seen"}')
                    frames += 1
                assert latest == pytest.approx(2, abs=0.15)
                assert frames > 50, "fewer than 25 frames per second"

                # A page that stops for a second gets the newest frame, not a backlog.
                await next_message(ws, "frame")
                await asyncio.sleep(1)
                await ws.send('{"type": "seen"}')
                assert (await next_message(ws, "frame"))["time"] == pytest.approx(3, abs=0.2)
                await ws.send("not json")
                await next_message(ws, "error")

            with pytest.raises(InvalidStatus):  # another website may not connect
                async with connect(f"ws://127.0.0.1:{port}/ws", origin="http://example.com"):
                    pass

    asyncio.run(check())


@pytest.mark.parametrize("path", ["/../server.py", "/%2e%2e/server.py", "/..%5cserver.py"])
def test_only_the_built_page_is_served(path):
    async def check():
        async with server.start(0) as running:
            port = running.sockets[0].getsockname()[1]
            reader, writer = await asyncio.open_connection("127.0.0.1", port)
            writer.write(f"GET {path} HTTP/1.1\r\nHost: localhost\r\n\r\n".encode())
            reply = await asyncio.wait_for(reader.read(), 5)
            writer.close()
            assert b" 404 " in reply.split(b"\r\n")[0]

    asyncio.run(check())


def test_the_lab_shows_every_system_untouched():
    systems = server.tour()
    assert [s["id"] for s in systems] == list(SYSTEMS)
    for system in systems:
        assert system["scene"]["id"] == system["id"]
        assert system["frame"]["time"] == 0
        assert not system["frame"]["running"]
        assert system["frame"]["geoms"]
