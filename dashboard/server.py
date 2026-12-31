"""Runs the dashboard on this computer: python dashboard/server.py

Serves the built page from web/dist and runs one MuJoCo simulation per browser tab.
"""

import argparse
import asyncio
import json
import mimetypes
import time
import webbrowser
from http import HTTPStatus
from pathlib import Path
from urllib.parse import unquote, urlsplit

from websockets.asyncio.server import serve
from websockets.datastructures import Headers
from websockets.exceptions import ConnectionClosed
from websockets.http11 import Response

from systems import SYSTEMS, Session
from training import Training, saved

training = Training()
DIST = (Path(__file__).parent / "web" / "dist").resolve()
FRAME_PAUSE = 0.005  # s; Windows rounds this up to about 1/64 s
NOT_BUILT = "The page is not built yet. In dashboard/web, run: npm install, then npm run build"


def serve_page(connection, request):
    """Answer normal page requests; let /ws through to become a WebSocket."""
    path = unquote(urlsplit(request.path).path)
    if path == "/ws":
        return None
    file = (DIST / path.lstrip("/")).resolve()
    if path == "/":
        file = DIST / "index.html"
    if not file.is_relative_to(DIST) or not file.is_file():
        text = NOT_BUILT if path == "/" else "Not found"
        return connection.respond(HTTPStatus.NOT_FOUND, text + "\n")
    body = file.read_bytes()
    kind = {".js": "text/javascript", ".css": "text/css"}.get(file.suffix)
    kind = kind or mimetypes.guess_type(file.name)[0] or "application/octet-stream"
    headers = Headers(
        {"Content-Type": kind, "Content-Length": str(len(body)), "Cache-Control": "no-cache"}
    )
    return Response(HTTPStatus.OK, "OK", headers, body)


def tour() -> list[dict]:
    """All systems, each as it looks before anyone touched it: they stand in one lab on the page."""
    systems = []
    for key, (name, build) in SYSTEMS.items():
        system = {"id": key, "name": name, "ready": build is not None}
        if build is not None:
            session = Session(key)
            system |= {"scene": session.describe(), "frame": session.frame()}
        systems.append(system)
    return systems


def start_training(session, message):
    task, minutes = message.get("task"), message.get("minutes")
    if task not in session.policy_paths():
        raise ValueError("Unknown training task.")
    if type(minutes) not in (int, float) or not 0 < minutes <= 240:
        raise ValueError("The training time must be between 0 and 240 minutes.")
    training.start(session.id, task, minutes, message.get("mode", "fast"))
    # Drain the worker even if all tabs close during a run.
    if getattr(training, "reader", None):
        training.reader.cancel()
    training.reader = asyncio.create_task(read_training(training))


async def read_training(run):
    while run.running:
        run.poll()
        await asyncio.sleep(FRAME_PAUSE if run.progress["mode"] != "fast" else 0.1)


def watching(session):
    return (training.running and training.progress["system"] == session.id
            and training.progress["mode"] != "fast")


async def talk(websocket):
    """Run one browser tab's simulation until it disconnects."""
    session: Session | None = None
    changed = False
    unseen = False  # a frame is on its way; wait, so a slow page never falls behind
    told = None  # the training news and saved policies that this page knows about

    async def send(message):
        await websocket.send(json.dumps(message))

    async def receive():
        nonlocal session, changed, unseen, told
        async for raw in websocket:
            try:
                message = json.loads(raw)
                kind = message.get("type") if isinstance(message, dict) else None
                if kind == "seen":
                    unseen = False
                    continue
                if kind == "open":
                    system = SYSTEMS.get(message.get("system"))
                    if system is None or system[1] is None:
                        raise ValueError("That system is not built yet.")
                    session = Session(message["system"])
                    told = None
                    await send(session.describe())
                elif kind == "train" and session is not None:
                    start_training(session, message)
                elif kind == "training-mode" and session is not None:
                    training.switch(session.id, message.get("mode"))
                elif kind == "stop-training":
                    training.stop()
                elif session is not None and not watching(session):
                    session.handle(message)
                changed = True
            except (ValueError, TypeError) as error:
                await send({"type": "error", "message": str(error)})

    async def tell_training():
        """Send news about training, and which policies exist, whenever that changes."""
        nonlocal told, changed
        paths = session.policy_paths()
        now = training.version, [p.stat().st_mtime if p.exists() else 0 for p in paths.values()]
        if now == told:
            return
        policies_changed = told is None or now[1] != told[1]
        told = now
        await send(training.progress)
        if policies_changed:
            session.refresh_policy()
            await send({"type": "policies", "saved": {k: saved(p) for k, p in paths.items()}})

    async def stream():
        nonlocal changed, unseen
        checked = 0.0
        viewer = shown = None
        last = time.perf_counter()
        while True:
            await asyncio.sleep(FRAME_PAUSE)
            now = time.perf_counter()
            elapsed, last = now - last, now
            if session is not None and (told is None or told[0] != training.version or now - checked > 0.25):
                checked = now
                await tell_training()
            if session is not None and watching(session):
                if viewer is None or viewer.id != session.id:
                    viewer = Session(session.id)
                    shown = None
                if not unseen and training.sample is not None and shown is not training.sample:
                    shown = training.sample
                    unseen = True
                    frame = viewer.training_frame(shown, training.progress["mode"])
                    frame["attempt"]["serverDelayMs"] = round((time.perf_counter() - shown["sent"]) * 1000, 1)
                    await send(frame)
                continue
            if viewer is not None:
                viewer = shown = None
                changed = True
            if session is None or not (session.running or changed):
                continue
            try:
                session.advance(elapsed)
            except ValueError as error:
                await send({"type": "error", "message": str(error)})
            if unseen:
                changed = True
                continue
            changed, unseen = False, True
            await send(session.frame())

    await send({"type": "systems", "systems": tour()})
    streaming = asyncio.create_task(stream())
    try:
        await receive()
    except ConnectionClosed:
        pass
    finally:
        streaming.cancel()
        await asyncio.gather(streaming, return_exceptions=True)


def start(port: int):
    """The server. Only pages from this computer may connect."""
    ports = (port, 5173)  # 5173 is Vite's development server
    origins = [f"http://{host}:{p}" for host in ("localhost", "127.0.0.1") for p in ports]
    return serve(
        talk, "127.0.0.1", port, process_request=serve_page, origins=origins, max_size=4096
    )


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--no-browser", action="store_true", help="do not open the page")
    args = parser.parse_args()
    async with start(args.port) as server:
        url = f"http://localhost:{args.port}"
        print(f"Dashboard running at {url} (press Ctrl+C to stop)", flush=True)
        if not args.no_browser:
            webbrowser.open(url)
        await server.serve_forever()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
    finally:
        training.close()
