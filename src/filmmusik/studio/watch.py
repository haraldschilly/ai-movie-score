"""Watch `songs/*.ly` and `output/*.mp3` and keep the live preview up to date.

Polling the modification times twice a second is plenty for a handful of
files, needs no extra package and also works on network drives.
"""

from __future__ import annotations

import asyncio
import time

from ..tools import OUT
from . import library
from .engrave import engrave, needs_engrave
from .hub import Hub

INTERVAL = 0.5
SETTLE = 0.4  # wait until a file has stopped changing (editors save in steps)


class Watcher:
    def __init__(self, hub: Hub) -> None:
        self.hub = hub
        self.ly: dict[str, float] = {}
        self.mp3: dict[str, float] = {}
        self.changed_at: dict[str, float] = {}
        self.queue: asyncio.Queue[str] = asyncio.Queue()
        self.queued: set[str] = set()
        self.busy: str | None = None

    def enqueue(self, name: str) -> None:
        if name not in self.queued:
            self.queued.add(name)
            self.queue.put_nowait(name)

    async def run(self) -> None:
        # first pass: engrave what is missing or outdated, most recently changed first
        songs = sorted(library.all_songs(), key=lambda p: p.stat().st_mtime, reverse=True)
        for p in songs:
            self.ly[p.stem] = p.stat().st_mtime
            if needs_engrave(p):
                self.enqueue(p.stem)
        for p in OUT.glob("*.mp3"):
            self.mp3[p.stem] = p.stat().st_mtime
        worker = asyncio.create_task(self.worker())
        try:
            while True:
                await asyncio.sleep(INTERVAL)
                self.scan()
        finally:
            worker.cancel()

    def scan(self) -> None:
        now = time.monotonic()
        seen = set()
        for p in library.all_songs():
            name = p.stem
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

        for p in OUT.glob("*.mp3"):
            try:
                m = p.stat().st_mtime
            except OSError:
                continue
            if self.mp3.get(p.stem) != m:
                self.mp3[p.stem] = m
                self.hub.publish({"type": "master_updated", "name": p.stem,
                                  "song": library.summary(p.stem)})

    async def worker(self) -> None:
        while True:
            name = await self.queue.get()
            self.queued.discard(name)
            path = library.song_path(name)
            if not path:
                continue
            self.busy = name
            self.hub.publish({"type": "engrave_started", "name": name})
            try:
                result = await asyncio.to_thread(engrave, path)
            except Exception as e:  # noqa: BLE001 - keep the studio alive
                result = {"ok": False, "errors": [{"line": 0, "col": 0, "message": str(e)}]}
            finally:
                self.busy = None
            self.hub.publish({
                "type": "song_updated",
                "name": name,
                "ok": result.get("ok"),
                "song": library.summary(name),
            })
