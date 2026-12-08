"""Watch the songs (`songs/*.ly`, `songs/<film>/*.ly`), the films and the masters
(`output/<id>.mp3`) and keep the live preview up to date.

Polling the modification times twice a second is plenty for a handful of
files, needs no extra package and also works on network drives.
"""

from __future__ import annotations

import asyncio
import sys
import time
import traceback

from pathlib import Path

from ..tools import FILM_RE, OUT, song_id
from . import library
from .engrave import engrave, needs_engrave
from .hub import Hub

INTERVAL = 0.5
SETTLE = 0.4  # wait until a file has stopped changing (editors save in steps)


def _warn(where: str) -> None:
    print(f"Klangbrücke: Fehler in {where} (läuft weiter):", file=sys.stderr)
    traceback.print_exc()


def masters() -> dict[str, Path]:
    """Song ID -> MP3: output/<song>.mp3 and output/<film>/<song>.mp3."""
    out = {p.stem: p for p in OUT.glob("*.mp3")}
    for p in OUT.glob("*/*.mp3"):
        if FILM_RE.match(p.parent.name):
            out[f"{p.parent.name}/{p.stem}"] = p
    return out


def safe_summary(name: str) -> dict | None:
    """The song may vanish or be half-written at any moment (Claude, an editor, git)."""
    try:
        return library.summary(name)
    except Exception:  # noqa: BLE001 - a broken song must not stop the preview
        _warn(f"summary({name})")
        return None


class Watcher:
    def __init__(self, hub: Hub) -> None:
        self.hub = hub
        self.ly: dict[str, float] = {}
        self.mp3: dict[str, float] = {}
        self.changed_at: dict[str, float] = {}
        self.queue: asyncio.Queue[str] = asyncio.Queue()
        self.queued: set[str] = set()
        self.busy: str | None = None
        self.films: list[dict] | None = None

    def enqueue(self, name: str) -> None:
        if name not in self.queued:
            self.queued.add(name)
            self.queue.put_nowait(name)

    async def run(self) -> None:
        # first pass: engrave what is missing or outdated, most recently changed first
        try:
            mtimes = {p: p.stat().st_mtime for p in library.all_songs() if p.exists()}
            for p in sorted(mtimes, key=mtimes.get, reverse=True):
                self.ly[song_id(p)] = mtimes[p]
                if needs_engrave(p):
                    self.enqueue(song_id(p))
            for name, p in masters().items():
                self.mp3[name] = p.stat().st_mtime
            self.films = library.films()
        except Exception:  # noqa: BLE001 - scan() catches up on the next round
            _warn("Start-Durchlauf")
        worker = asyncio.create_task(self.worker())
        try:
            while True:
                await asyncio.sleep(INTERVAL)
                try:
                    self.scan()
                except Exception:  # noqa: BLE001 - one bad round must not end the watcher
                    _warn("scan")
        finally:
            worker.cancel()

    def scan(self) -> None:
        now = time.monotonic()
        seen = set()
        films = library.films()
        if films != self.films:
            # before the songs: a new film's header is there when its first song arrives
            self.films = films
            self.hub.publish({"type": "films_changed", "films": films})
        for p in library.all_songs():
            name = song_id(p)
            seen.add(name)
            try:
                m = p.stat().st_mtime
            except OSError:
                continue
            if self.ly.get(name) != m:
                if name not in self.ly:
                    self.hub.publish({"type": "song_added", "name": name})
                self.ly[name] = m
                self.changed_at[name] = now
                self.hub.publish({"type": "song_changed", "name": name, "mtime": m})
        for name in list(self.ly):
            if name not in seen:
                del self.ly[name]
                self.hub.publish({"type": "song_removed", "name": name})
        for name, t in list(self.changed_at.items()):
            if now - t >= SETTLE:
                del self.changed_at[name]
                self.enqueue(name)

        for name, p in masters().items():
            try:
                m = p.stat().st_mtime
            except OSError:
                continue
            if self.mp3.get(name) != m:
                self.mp3[name] = m
                self.hub.publish({"type": "master_updated", "name": name,
                                  "song": safe_summary(name)})

    async def worker(self) -> None:
        while True:
            name = await self.queue.get()
            self.queued.discard(name)
            try:
                await self._engrave_one(name)
            except Exception:  # noqa: BLE001 - the worker must survive every song
                _warn(f"Vorschau für {name}")
            finally:
                self.busy = None

    async def _engrave_one(self, name: str) -> None:
        path = library.song_path(name)
        if not path:
            return
        self.busy = name
        self.hub.publish({"type": "engrave_started", "name": name})
        try:
            result = await asyncio.to_thread(engrave, path)
        except Exception as e:  # noqa: BLE001 - keep the studio alive
            result = {"ok": False, "errors": [{"line": 0, "col": 0, "message": str(e)}]}
        self.busy = None
        self.hub.publish({
            "type": "song_updated",
            "name": name,
            "ok": result.get("ok"),
            "song": safe_summary(name),
        })
