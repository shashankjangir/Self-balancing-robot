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


async def talk(websocket):
    """Run one browser tab's simulation until it disconnects."""
    session: Session | None = None
    changed = False
    unseen = False  # a frame is on its way; wait, so a slow page never falls behind

    async def send(message):
        await websocket.send(json.dumps(message))

    async def receive():
        nonlocal session, changed, unseen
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
                    await send(session.describe())
                elif session is not None:
                    session.handle(message)
                changed = True
            except (ValueError, TypeError) as error:
                await send({"type": "error", "message": str(error)})

    async def stream():
        nonlocal changed, unseen
        last = time.perf_counter()
        while True:
            await asyncio.sleep(FRAME_PAUSE)
            now = time.perf_counter()
            elapsed, last = now - last, now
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

    await send(
        {
            "type": "systems",
            "systems": [
                {"id": key, "name": name, "ready": build is not None}
                for key, (name, build) in SYSTEMS.items()
            ],
        }
    )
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
