"""Checks dragging with the mouse, training from the page, and learned controllers."""

import asyncio
import json
import time

import numpy as np
import pytest
from websockets.asyncio.client import connect

import server
import training
from control import Lqr
from learning import Trainer
from systems import SYSTEMS, Session

READY = [key for key, (_, view) in SYSTEMS.items() if view]


@pytest.fixture
def session():
    return Session("cart-pendulum")


def grab(session, part, offset=(0, 0, 0)):
    """Take hold of a part at its middle, and return that point."""
    model, data = session.system.model, session.system.data
    at = data.geom(part).xpos + offset
    session.handle({"type": "grab", "geom": model.geom(part).id, "at": at.tolist()})
    return at


def test_dragging_while_running_pulls(session):
    at = grab(session, "cart")
    session.handle({"type": "drag", "to": (at + [0.3, 0, 0]).tolist()})
    session.handle({"type": "run", "running": True})
    session.advance(0.1)
    assert session.frame()["readings"]["position"] > 0.01
    assert session.frame()["grab"]["to"][0] == pytest.approx(0.3)
    session.handle({"type": "release"})
    assert session.frame()["grab"] is None
    assert not session.system.data.qfrc_applied.any()


def test_dragging_while_paused_places(session):
    at = grab(session, "pole")
    target = at + [0.2, 0, -0.1]
    session.handle({"type": "drag", "to": target.tolist()})
    placed = session.system.data.geom("pole").xpos
    np.testing.assert_allclose(placed[[0, 2]], target[[0, 2]], atol=0.01)
    assert not session.system.data.qvel.any() and session.system.data.time == 0
    session.handle({"type": "drag", "to": [50, 0, 0]})  # out of reach: stops at the rail's end
    assert abs(session.system.data.qpos[0]) <= 1


def test_only_real_parts_can_be_grabbed(session):
    rail = session.system.model.geom("rail").id
    for bad in (
        {"type": "grab", "geom": rail, "at": [0, 0, 0]},
        {"type": "grab", "geom": 99, "at": [0, 0, 0]},
        {"type": "grab", "geom": 2, "at": [0, 0]},
        {"type": "grab", "geom": 2, "at": [0, 0, "x"]},
        {"type": "grab", "geom": 2, "at": [0, 0, float("nan")]},
    ):
        with pytest.raises(ValueError):
            session.handle(bad)


@pytest.mark.parametrize("system", READY)
def test_every_system_runs_with_every_controller(system):
    session = Session(system)
    json.dumps(session.describe())
    for controller in session.system.controllers:
        if controller.id.startswith("learned-"):
            continue
        session.handle({"type": "controller", "id": controller.id})
        for setting in controller.settings:
            for value in (setting.min, setting.max, setting.default):
                session.handle({"type": "setting", "id": setting.id, "value": value})
        session.handle({"type": "reset"})
        session.handle({"type": "run", "running": True})
        for _ in range(20):
            session.advance(0.05)
        frame = session.frame()
        json.dumps(frame, allow_nan=False)
        assert frame["time"] == pytest.approx(1, abs=0.01)


@pytest.mark.parametrize("system", READY)
def test_every_system_survives_its_physical_settings(system):
    session = Session(system)
    session.handle({"type": "controller", "id": "lqr"})
    for pick in ("min", "max"):
        for control in session.system.params:
            session.handle({"type": "param", "id": control.id, "value": getattr(control, pick)})
        session.handle({"type": "run", "running": True})
        for _ in range(20):
            session.advance(0.05)
        json.dumps(session.frame(), allow_nan=False)


@pytest.mark.parametrize("system", READY)
def test_every_grabbable_part_can_be_placed_and_pulled(system):
    session = Session(system)
    parts = session.describe()["grabbable"]
    assert parts
    for running in (False, True):
        for geom in parts:
            at = session.system.data.geom_xpos[geom]
            session.handle({"type": "run", "running": running})
            session.handle({"type": "grab", "geom": geom, "at": at.tolist()})
            session.handle({"type": "drag", "to": (at + [0.05, 0.02, 0.02]).tolist()})
            session.advance(0.05)
            session.handle({"type": "release"})
            json.dumps(session.frame(), allow_nan=False)


@pytest.mark.parametrize("system", READY)
def test_every_task_can_be_practised(system):
    """One round, in memory. It shows that the numbers work, not that anything is learned."""
    plant = Session(system).system.plant
    for task in plant.tasks:
        trainer = Trainer(plant, task, copies=32)
        assert 0 <= trainer.round() <= 1
        assert all(np.isfinite(w).all() for w in trainer.actor.weights)


def test_learned_controller_uses_the_saved_policy(session, tmp_path, monkeypatch):
    monkeypatch.setattr(session.system, "policy_path", lambda task: tmp_path / f"{task}.npz")
    with pytest.raises(ValueError, match="no trained policy"):
        session.handle({"type": "controller", "id": "learned-balance"})
    trainer = Trainer(session.system.plant, "balance", copies=32)
    trainer.policy().save(tmp_path / "balance.npz")
    session.handle({"type": "controller", "id": "learned-balance"})
    session.handle({"type": "run", "running": True})
    session.advance(0.05)


def test_training_from_the_page(tmp_path, monkeypatch):
    """Starts a training run of a second or two through the server, into a scratch folder."""
    monkeypatch.setattr(training.train, "policy_path", lambda system, task: tmp_path / f"{task}.npz")
    monkeypatch.setattr(server, "training", training.Training())

    async def check():
        async with server.start(0) as running:
            port = running.sockets[0].getsockname()[1]
            async with connect(f"ws://127.0.0.1:{port}/ws", origin="http://localhost:5173") as ws:
                async def news(state):
                    began = time.perf_counter()
                    while time.perf_counter() - began < 60:
                        message = json.loads(await asyncio.wait_for(ws.recv(), 60))
                        assert message["type"] != "error" or state == "error", message
                        if message["type"] == "error" or message.get("state") == state:
                            return message
                    raise TimeoutError(state)

                await ws.send(json.dumps({"type": "open", "system": "cart-pendulum"}))
                await news("idle")
                await ws.send(json.dumps({"type": "train", "task": "nope", "minutes": 1}))
                await news("error")
                start = {"type": "train", "task": "balance", "minutes": 30}
                await ws.send(json.dumps(start))
                message = await news("running")
                while not message["steps"]:
                    message = await news("running")
                await ws.send(json.dumps(start))
                assert "already" in (await news("error"))["message"]
                await ws.send(json.dumps({"type": "stop-training"}))
                message = await news("stopped")
                assert message["system"] == "cart-pendulum" and 0 < message["scores"][0] < 1

    asyncio.run(check())
    policy = training.saved(tmp_path / "balance.npz")
    assert policy["steps"] > 0


def test_shared_lqr_can_replace_the_cart_lessons_lqr(session):
    import lqr

    np.testing.assert_allclose(Lqr(session.system.plant).gains[0], lqr.Lqr().gains, rtol=1e-6)

def test_switch_modes_in_one_training_run(tmp_path, monkeypatch):
    monkeypatch.setattr(training.train, "policy_path", lambda system, task: tmp_path / "switch.npz")
    run = training.Training()
    monkeypatch.setattr(server, "training", run)

    async def check():
        async with server.start(0) as running:
            port = running.sockets[0].getsockname()[1]
            async with connect(f"ws://127.0.0.1:{port}/ws", origin="http://localhost:5173") as ws:
                async def until(matches):
                    deadline = time.monotonic() + 30
                    while True:
                        msg = json.loads(await asyncio.wait_for(ws.recv(), deadline - time.monotonic()))
                        if msg["type"] == "frame":
                            await ws.send('{"type":"seen"}')
                        assert msg.get("state") != "error", msg
                        if matches(msg):
                            return msg

                await ws.send('{"type":"open","system":"two-wheel-robot"}')
                await until(lambda m: m.get("state") == "idle")
                await ws.send('{"type":"train","task":"balance","mode":"fast","minutes":2}')
                last = await until(lambda m: m.get("steps", 0) > 0)
                worker = run._process.pid
                await ws.send('{"type":"training-mode","mode":"invalid"}')
                assert "Unknown" in (await until(lambda m: m["type"] == "error"))["message"]
                episode = 0
                for mode in ("live", "preview", "fast", "preview", "live", "fast"):
                    await ws.send(json.dumps({"type": "training-mode", "mode": mode}))
                    current = await until(lambda m: m["type"] == "training" and m["mode"] == mode)
                    assert current["state"] == "running" and run._process.pid == worker
                    assert current["steps"] >= last["steps"] and current["elapsed"] >= last["elapsed"]
                    assert current["scores"][:len(last["scores"])] == last["scores"]
                    frame = await until(lambda m: m["type"] == "frame")
                    if mode == "fast":
                        assert "attempt" not in frame
                    else:
                        assert frame["mode"] == mode and "attempt" in frame
                        if mode == "live":
                            assert frame["attempt"]["episode"] > episode
                            episode = frame["attempt"]["episode"]
                    last = await until(lambda m: m.get("steps", 0) > current["steps"])
                await ws.send('{"type":"stop-training"}')
                await until(lambda m: m.get("state") == "stopped")

    try:
        asyncio.run(check())
    finally:
        run.close()
