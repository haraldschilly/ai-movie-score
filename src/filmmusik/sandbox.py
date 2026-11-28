"""LilyPond in a sandbox: Linux only, with bubblewrap (`bwrap`).

A song is a program (Scheme), and `lysafe.py` is a check, not a wall. On Linux the second
wall is bubblewrap: LilyPond runs with

- no network, no other processes, no environment variables (API keys stay outside),
- the whole system read-only, all home folders and /run hidden (keys, browser data, sockets),
- the repo read-only, and exactly one folder writable: where this run puts its output.

Windows and macOS have nothing comparable that we could ship, so there LilyPond runs without
it (the README says so); `lysafe` is then the only wall. `uv run check` shows the state.
Set FILMMUSIK_SANDBOX=0 to switch it off for debugging.
"""

from __future__ import annotations

import functools
import os
import shutil
import subprocess
import sys
from pathlib import Path

from .tools import OUT, ROOT, lilypond_exe

IS_LINUX = sys.platform.startswith("linux")


def _bwrap() -> str | None:
    return shutil.which("bwrap")


def _base(bwrap: str, writable: Path) -> list[str]:
    home = Path.home()
    args = [
        bwrap, "--unshare-all", "--die-with-parent", "--new-session", "--clearenv",
        "--ro-bind", "/", "/",
        "--tmpfs", "/home", "--tmpfs", "/run", "--tmpfs", "/tmp",
        "--dev", "/dev", "--proc", "/proc",
    ]
    if not str(home).startswith("/home/") and home != Path("/") and home.exists():
        args += ["--tmpfs", str(home)]
    if Path("/root").exists():
        args += ["--tmpfs", "/root"]
    # what LilyPond needs, read-only: the repo (songs, studio settings) and its own install
    args += ["--ro-bind", str(ROOT), str(ROOT)]
    try:
        lily_root = Path(lilypond_exe()).resolve().parent.parent
        if ROOT not in lily_root.parents and lily_root != ROOT:
            args += ["--ro-bind", str(lily_root), str(lily_root)]
    except Exception:  # noqa: BLE001 - lilypond missing: the run itself reports that
        pass
    writable = writable.resolve()
    args += ["--bind", str(writable), str(writable)]
    for k, v in (("PATH", "/usr/bin:/bin"), ("HOME", "/tmp"), ("LANG", "C.UTF-8"),
                 ("LC_ALL", os.environ.get("LC_ALL", "C.UTF-8"))):
        args += ["--setenv", k, v]
    return [*args, "--chdir", str(ROOT), "--"]


@functools.lru_cache(maxsize=1)
def status() -> tuple[bool, str]:
    """(active, text for `check` and the Technik view)."""
    if os.environ.get("FILMMUSIK_SANDBOX") == "0":
        return False, "aus (FILMMUSIK_SANDBOX=0)"
    if not IS_LINUX:
        return False, "nur unter Linux (hier läuft LilyPond ohne Sandbox, nur mit der Song-Prüfung)"
    bwrap = _bwrap()
    if not bwrap:
        return False, "fehlt: `sudo apt install bubblewrap` (empfohlen, sonst nur die Song-Prüfung)"
    try:
        OUT.mkdir(exist_ok=True)
        r = subprocess.run([*_base(bwrap, OUT), "true"],
                           capture_output=True, text=True, timeout=20, check=False)
    except (OSError, subprocess.TimeoutExpired) as e:
        return False, f"bubblewrap startet nicht ({e})"
    if r.returncode:
        return False, f"bubblewrap startet nicht: {(r.stderr or '').strip()[:200]}"
    return True, f"aktiv ({bwrap})"


def wrap(argv: list[str], writable: Path) -> list[str]:
    """argv as given, run inside the sandbox if there is one. Only `writable` may be written."""
    active, _ = status()
    if not active:
        return [str(a) for a in argv]
    return [*_base(_bwrap() or "bwrap", writable), *(str(a) for a in argv)]
