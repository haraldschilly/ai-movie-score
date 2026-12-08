"""Klangbrücke-Server: HTTP + WebSocket für die Studio-Oberfläche.

    uv run studio                    # startet und öffnet den Browser
    uv run studio --no-browser       # nur Server (z. B. per SSH)
    uv run studio --port 9000

Lauscht nur auf 127.0.0.1 (nicht im Netzwerk sichtbar).
"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import functools
import json
import os
import re
import signal
import socket
import sys
import time
import urllib.parse
import webbrowser
from pathlib import Path
from typing import Any

import uvicorn
from starlette.applications import Starlette
from starlette.convertors import Convertor, register_url_convertor
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, Response
from starlette.routing import Mount, Route, WebSocketRoute
from starlette.staticfiles import StaticFiles
from starlette.websockets import WebSocket, WebSocketDisconnect

from ..check import running_studio
from ..tools import OUT, ToolError, ascii_fold, from_key, key, lilypond_exe, setup_console, soundfont
from . import library
from .engrave import STUDIO, read_json, song_dir
from .hub import Hub
from .master import Master
from .watch import Watcher

STATIC = Path(__file__).parent / "static"
SERVER_INFO = STUDIO / "server.json"
NO_CACHE = {"Cache-Control": "no-cache"}
# Files LilyPond made from song text (the preview SVG can contain raw song strings): never
# let them run as a page of the studio's origin when opened directly. The studio itself
# only fetch()es them and cleans the SVG in score.js.
INERT = {**NO_CACHE, "Content-Security-Policy": "sandbox; default-src 'none'; style-src 'unsafe-inline'",
         "X-Content-Type-Options": "nosniff"}


class SongConvertor(Convertor):
    """A song in a URL: `band` or `nachtwald~01-vorspann` (one path segment), handed to the
    handlers as the ID `nachtwald/01-vorspann`. Whether it is valid, library.song_path decides."""

    regex = r"[A-Za-z0-9][A-Za-z0-9_~-]{0,127}"

    def convert(self, value: str) -> str:
        return from_key(value)

    def to_string(self, value: str) -> str:
        return key(value)


register_url_convertor("song", SongConvertor())


class StudioFiles(StaticFiles):
    """Static UI files, always revalidated (ETag) so an update shows up on reload."""

    def file_response(self, *args: Any, **kwargs: Any) -> Response:
        response = super().file_response(*args, **kwargs)
        response.headers["Cache-Control"] = "no-cache"
        return response


class Studio:
    """Everything the request handlers share."""

    def __init__(self, hub: Hub) -> None:
        self.hub = hub
        self.watcher = Watcher(hub)
        self.master = Master(hub)
        self.status: dict[str, Any] = {}
        self.chat: Any = None  # set by chat.attach() when the Agent SDK is available

    def snapshot(self) -> dict:
        return {
            "type": "hello",
            "status": self.status,
            "songs": library.song_list(),
            "films": library.films(),
            "engraving": self.watcher.busy,
            "mastering": sorted(self.master.running),
            "chat": self.chat.state() if self.chat else {"available": False},
        }

    async def refresh_status(self) -> None:
        # like `uv run check`: may download the SoundFont once
        self.status = await asyncio.to_thread(library.system_status, True)
        self.hub.publish({"type": "status", "status": self.status})


def download_disposition(title: str, name: str) -> str:
    """`attachment` with the song title as file name ("Der Schelm.mp3"), safe for headers."""
    clean = re.sub(r'[\x00-\x1f\x7f"\\/:*?<>|]+', " ", title).strip(" .") or name
    clean = " ".join(clean.split())[:80]
    ascii_name = ascii_fold(clean).strip() or name
    return (f'attachment; filename="{ascii_name}.mp3"; '
            f"filename*=UTF-8''{urllib.parse.quote(clean + '.mp3', safe='')}")


# LilyPond sets text in C059 ("serif" in its fontconfig) and measures with it; with the
# browser's own serif, instrument names come out wider and run into the clef. The studio
# hands the score the same font files from the LilyPond install (only these names).
SCORE_FONTS = {"C059-Roman.otf", "C059-Bold.otf", "C059-Italic.otf", "C059-BdIta.otf"}


@functools.lru_cache(maxsize=1)
def score_font_dir() -> Path | None:
    try:
        root = Path(lilypond_exe()).resolve().parent.parent
    except (ToolError, OSError):
        return None
    hit = next(root.glob("share/lilypond/*/fonts/otf/C059-Roman.otf"), None)
    return hit.parent if hit else None


def not_found(what: str = "Nicht gefunden") -> JSONResponse:
    return JSONResponse({"error": what}, status_code=404)


LOCAL_HOSTS = {"127.0.0.1", "localhost"}


class LocalOnly:
    """Only the studio's own tab on this machine may talk to the server.

    - Host must be 127.0.0.1/localhost: stops DNS rebinding (evil.example → 127.0.0.1).
    - Origin, if the browser sends one, must be the studio itself. Browsers apply no CORS
      to WebSockets, and a plain POST from any website reaches the server, so without
      this any open tab could read the chat and give Claude orders.
    """

    def __init__(self, app: Any) -> None:
        self.app = app

    async def __call__(self, scope: dict, receive: Any, send: Any) -> None:
        if scope["type"] in ("http", "websocket"):
            headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope["headers"]}
            host = headers.get("host", "")
            origin = headers.get("origin")
            ok = host.rsplit(":", 1)[0] in LOCAL_HOSTS and (origin is None or origin == f"http://{host}")
            if not ok:
                if scope["type"] == "websocket":
                    await send({"type": "websocket.close", "code": 1008})
                else:
                    await Response("Forbidden", status_code=403)(scope, receive, send)
                return
        await self.app(scope, receive, send)


def make_app(studio: Studio) -> LocalOnly:
    async def state(request: Request) -> Response:
        return JSONResponse(studio.snapshot())

    async def songs(request: Request) -> Response:
        return JSONResponse(library.song_list())

    async def films(request: Request) -> Response:
        if request.method == "POST":
            # "+ Neuer Film": folder and film.md at once; every field is optional
            try:
                body = await request.json()
            except ValueError:
                body = None
            if not isinstance(body, dict):
                return JSONResponse({"error": "Das hat nicht geklappt. Versuch es nochmal."}, status_code=400)
            try:
                film = await asyncio.to_thread(library.create_film, body.get("title"), body.get("about"),
                                               body.get("moods"))
            except ValueError as e:
                return JSONResponse({"error": str(e)}, status_code=400)
            # this tab takes the list from the answer; other tabs hear it from the watcher
            return JSONResponse({"film": film, "films": library.films()}, status_code=201)
        return JSONResponse(library.films())

    async def song(request: Request) -> Response:
        name = request.path_params["name"]
        path = library.song_path(name)
        if not path:
            return not_found("Song nicht gefunden")
        if request.method == "PUT":
            body = await request.json()
            source, base = body.get("source"), body.get("mtime")
            if not isinstance(source, str):
                return JSONResponse({"error": "source fehlt"}, status_code=400)
            current = path.stat().st_mtime
            if base is not None and abs(float(base) - current) > 1e-6:
                return JSONResponse(
                    {"error": "conflict", "mtime": current,
                     "source": path.read_text(encoding="utf-8", errors="replace")},
                    status_code=409,
                )
            tmp = path.with_name(f".{path.name}.part")
            with tmp.open("w", encoding="utf-8", newline="") as f:
                f.write(source)
            tmp.replace(path)
            return JSONResponse({"mtime": path.stat().st_mtime})
        return JSONResponse({
            **library.summary(name),
            "source": path.read_text(encoding="utf-8", errors="replace"),
        })

    async def notes(request: Request) -> Response:
        data = library.notes(request.path_params["name"])
        return JSONResponse(data, headers=NO_CACHE) if data else not_found()

    async def engrave_info(request: Request) -> Response:
        """The last preview run with LilyPond's log, for the Technik view."""
        name = request.path_params["name"]
        info = read_json(song_dir(name) / "engrave.json") if library.song_path(name) else None
        return JSONResponse(info, headers=NO_CACHE) if info else not_found()

    def studio_file(filename: str, media_type: str):
        async def handler(request: Request) -> Response:
            name = request.path_params["name"]
            if not library.song_path(name):
                return not_found()
            p = song_dir(name) / filename
            return FileResponse(p, media_type=media_type, headers=INERT) if p.exists() else not_found()
        return handler

    async def master_mp3(request: Request) -> Response:
        name = request.path_params["name"]
        p = OUT / f"{name}.mp3"
        if not library.song_path(name) or not p.exists():
            return not_found()
        headers = dict(NO_CACHE)
        if request.query_params.get("download"):
            stem = name.rsplit("/", 1)[-1]
            title = (library.summary(name) or {}).get("title") or stem
            headers["Content-Disposition"] = download_disposition(title, stem)
        return FileResponse(p, media_type="audio/mpeg", headers=headers)

    async def master_start(request: Request) -> Response:
        name = request.path_params["name"]
        if not library.song_path(name):
            return not_found()
        started = studio.master.start(name)
        return JSONResponse({"started": started}, status_code=202 if started else 409)

    async def score_font(request: Request) -> Response:
        name = request.path_params["file"]
        folder = score_font_dir()
        if name not in SCORE_FONTS or not folder or not (folder / name).is_file():
            return not_found()
        return FileResponse(folder / name, media_type="font/otf", headers={"Cache-Control": "max-age=86400"})

    async def sf2(request: Request) -> Response:
        try:
            p = soundfont(auto=False)
        except ToolError as e:
            return not_found(str(e))
        return FileResponse(p, media_type="application/octet-stream",
                            headers={"Cache-Control": "max-age=86400"})

    async def ws(websocket: WebSocket) -> None:
        await websocket.accept()
        q = studio.hub.subscribe()
        try:
            await websocket.send_json(studio.snapshot())

            async def sender() -> None:
                while True:
                    await websocket.send_json(await q.get())

            async def receiver() -> None:
                while True:
                    msg = await websocket.receive_json()
                    await handle(msg)

            async def handle(msg: dict) -> None:
                kind = msg.get("type", "")
                if kind.startswith("chat.") and studio.chat:
                    await studio.chat.handle(msg)
                elif kind.startswith("chat."):
                    await websocket.send_json({"type": "chat_error",
                                               "message": "Die Kommunikation ist gerade nicht verfügbar."})
                elif kind == "ping":
                    await websocket.send_json({"type": "pong"})

            tasks = [asyncio.create_task(sender()), asyncio.create_task(receiver())]
            done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_EXCEPTION)
            for t in pending:
                t.cancel()
            for t in done:
                with contextlib.suppress(WebSocketDisconnect, RuntimeError, asyncio.CancelledError):
                    t.result()
        except WebSocketDisconnect:
            pass
        finally:
            studio.hub.unsubscribe(q)

    routes = [
        Route("/api/state", state),
        Route("/api/songs", songs),
        Route("/api/films", films, methods=["GET", "POST"]),
        Route("/api/songs/{name:song}", song, methods=["GET", "PUT"]),
        Route("/api/songs/{name:song}/notes", notes),
        Route("/api/songs/{name:song}/engrave", engrave_info),
        Route("/api/songs/{name:song}/score.svg", studio_file("score.svg", "image/svg+xml")),
        Route("/api/songs/{name:song}/score.midi", studio_file("score.midi", "audio/midi")),
        Route("/api/songs/{name:song}/master.mp3", master_mp3),
        Route("/api/songs/{name:song}/master", master_start, methods=["POST"]),
        Route("/soundfont.sf2", sf2),
        Route("/score-fonts/{file}", score_font),
        WebSocketRoute("/ws", ws),
        Mount("/", StudioFiles(directory=STATIC, html=True, check_dir=False)),
    ]
    return LocalOnly(Starlette(routes=routes))


def free_port(start: int) -> int:
    for port in range(start, start + 50):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if os.name != "nt":  # like uvicorn: old TIME_WAIT connections do not block the port
                s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                s.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    raise SystemExit(f"Kein freier Port ab {start} gefunden.")


def forget_server_info() -> None:
    """Remove server.json, but only our own: another studio must stay findable."""
    with contextlib.suppress(OSError, ValueError, AttributeError):
        if json.loads(SERVER_INFO.read_text(encoding="utf-8")).get("pid") == os.getpid():
            SERVER_INFO.unlink()


async def serve(port: int, open_browser: bool) -> None:
    hub = Hub(asyncio.get_running_loop())
    studio = Studio(hub)
    with contextlib.suppress(ImportError):
        from . import chat
        chat.attach(studio)
    app = make_app(studio)
    url = f"http://127.0.0.1:{port}/"
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning",
                                           ws_ping_interval=20))
    STUDIO.mkdir(parents=True, exist_ok=True)

    async def after_start() -> None:
        while not server.started:
            await asyncio.sleep(0.05)
        SERVER_INFO.write_text(json.dumps({"url": url, "port": port, "pid": os.getpid(),
                                           "started": time.time()}), encoding="utf-8")
        print(f"Klangbrücke läuft: {url}\n  (Beenden: Strg+C)", flush=True)
        if open_browser:
            await asyncio.to_thread(webbrowser.open, url)

    tasks = [
        asyncio.create_task(studio.watcher.run()),
        asyncio.create_task(studio.refresh_status()),
        asyncio.create_task(after_start()),
    ]
    try:
        await server.serve()
    finally:
        for t in tasks:
            t.cancel()
        if studio.chat:
            await studio.chat.close()
        forget_server_info()


def main() -> None:
    setup_console()
    ap = argparse.ArgumentParser(description="Klangbrücke – Studio-Oberfläche im Browser")
    ap.add_argument("--port", type=int, default=8765, help="Port (Standard 8765, sonst der nächste freie)")
    ap.add_argument("--no-browser", action="store_true", help="Browser nicht automatisch öffnen")
    a = ap.parse_args()
    # one studio at a time: two would engrave the same songs and share one chat
    url = running_studio()
    if url:
        print(f"Klangbrücke läuft schon: {url}", flush=True)
        if not a.no_browser:
            webbrowser.open(url)
        return
    # uvicorn re-raises SIGTERM after its graceful shutdown; make that a normal exit
    # so the cleanup in serve() (server.json, chat process) still runs
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    # asyncio.run uses the Proactor loop on Windows, which subprocesses need
    with contextlib.suppress(KeyboardInterrupt):
        asyncio.run(serve(free_port(a.port), not a.no_browser))


if __name__ == "__main__":
    main()
