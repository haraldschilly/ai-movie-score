"""Fan-out of studio events to all connected browser tabs (WebSocket)."""

from __future__ import annotations

import asyncio
from typing import Any


class Hub:
    def __init__(self, loop: asyncio.AbstractEventLoop) -> None:
        self.loop = loop
        self.clients: set[asyncio.Queue] = set()

    def subscribe(self) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=1000)
        self.clients.add(q)
        return q

    def unsubscribe(self, q: asyncio.Queue) -> None:
        self.clients.discard(q)

    def publish(self, event: dict[str, Any]) -> None:
        """Call from the event loop."""
        for q in list(self.clients):
            try:
                q.put_nowait(event)
            except asyncio.QueueFull:  # a stuck tab must not block the others
                self.clients.discard(q)

    def publish_threadsafe(self, event: dict[str, Any]) -> None:
        """Call from worker threads."""
        self.loop.call_soon_threadsafe(self.publish, event)
