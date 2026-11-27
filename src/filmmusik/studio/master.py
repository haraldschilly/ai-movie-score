"""MASTER ERSTELLEN: run the normal render pipeline for one song and stream its output.

Runs `python -m filmmusik.render <name>` as a subprocess, exactly what
`uv run render <name>` does, so the studio and the CLI can never drift apart.
"""

from __future__ import annotations

import asyncio
import os
import subprocess
import sys

from ..tools import ROOT
from .hub import Hub


class Master:
    def __init__(self, hub: Hub) -> None:
        self.hub = hub
        self.running: set[str] = set()

    def start(self, name: str) -> bool:
        if name in self.running:
            return False
        self.running.add(name)
        asyncio.get_running_loop().run_in_executor(None, self._run, name)
        return True

    def _run(self, name: str) -> None:
        pub = self.hub.publish_threadsafe
        pub({"type": "master_started", "name": name})
        env = {**os.environ, "PYTHONUNBUFFERED": "1", "PYTHONIOENCODING": "utf-8"}
        ok = False
        try:
            proc = subprocess.Popen(
                [sys.executable, "-m", "filmmusik.render", name],
                cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, encoding="utf-8", errors="replace", env=env,
            )
            assert proc.stdout
            for line in proc.stdout:
                if line.strip():
                    pub({"type": "master_log", "name": name, "line": line.rstrip()})
            ok = proc.wait() == 0
        except OSError as e:
            pub({"type": "master_log", "name": name, "line": f"Fehler: {e}"})
        finally:
            self.running.discard(name)
            pub({"type": "master_done", "name": name, "ok": ok})
