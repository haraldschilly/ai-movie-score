"""LilyPond in a sandbox: Linux only, with bubblewrap (`bwrap`).

A song is a program (Scheme), and `lysafe.py` is a check, not a wall. On Linux the second
wall is bubblewrap: LilyPond runs with

- no network, no other processes, no environment variables (API keys stay outside),
- only the system programs (/usr, /etc) and LilyPond itself readable: no home folders, no /srv,
  /var, /run, no repo (LilyPond gets a checked copy of the song in its work folder),
- exactly one folder writable: where this run puts its output. What comes back from there is
  taken only as a regular file (take(): no symlinks, FIFOs or giant files).

Windows and macOS have nothing comparable that we could ship, so there LilyPond runs without
it (the README says so); `lysafe` is then the only wall. `uv run check` shows the state.
Set FILMMUSIK_SANDBOX=0 to switch it off for debugging.
"""

from __future__ import annotations

import os
import shutil
import stat
import subprocess
import sys
import threading
from pathlib import Path

from .tools import OUT, ROOT, lilypond_exe

IS_LINUX = sys.platform.startswith("linux")


def _bwrap() -> str | None:
    return shutil.which("bwrap")


def _lily_root() -> Path | None:
    try:
        return Path(lilypond_exe()).resolve().parent.parent
    except Exception:  # noqa: BLE001 - lilypond missing: the run itself reports that
        return None


def _base(bwrap: str, writable: Path, readable: list[Path] | tuple[Path, ...] = ()) -> list[str]:
    """Only what LilyPond needs is mounted (an allowlist, not "everything but …"):
    the system programs and libraries (/usr, /etc), LilyPond's own install, the files in
    `readable`, and the one writable folder. Home folders, /srv, /var, /opt, /mnt, the repo
    with its .git … simply do not exist inside."""
    args = [bwrap, "--unshare-all", "--die-with-parent", "--new-session", "--clearenv",
            "--ro-bind", "/usr", "/usr", "--ro-bind", "/etc", "/etc"]
    for d in ("/bin", "/sbin", "/lib", "/lib32", "/lib64", "/libx32"):
        p = Path(d)
        if p.is_symlink():  # merged /usr: /bin -> usr/bin
            args += ["--symlink", os.readlink(p), d]
        elif p.is_dir():
            args += ["--ro-bind", d, d]
    args += ["--tmpfs", "/tmp", "--dev", "/dev", "--proc", "/proc"]
    lily = _lily_root()
    for p in [lily, *readable]:
        if p is not None and p.exists():
            q = str(Path(p).resolve())
            args += ["--ro-bind", q, q]
    w = str(writable.resolve())
    args += ["--bind", w, w]
    # fixed environment: English messages (engrave parses them), no keys from outside
    for k, v in (("PATH", "/usr/bin:/bin"), ("HOME", "/tmp"), ("LANG", "C.UTF-8"),
                 ("LC_ALL", "C.UTF-8"), ("LANGUAGE", "C")):
        args += ["--setenv", k, v]
    # bwrap creates the (empty) path up to ROOT, so relative paths in argv keep working
    return [*args, "--dir", str(ROOT), "--chdir", str(ROOT), "--"]


_active: tuple[bool, str] | None = None


def status() -> tuple[bool, str]:
    """(active, text for `check` and the Technik view). Only a working sandbox is remembered;
    after a failed probe the next run tries again (no silent switch-off for the whole session)."""
    global _active
    if _active is not None:
        return _active
    result = _probe()
    if result[0]:
        _active = result
    return result


def _clear() -> None:  # for tests
    global _active
    _active = None


def _probe() -> tuple[bool, str]:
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


def clear(folder: Path) -> None:
    """Remove a work folder completely, even if the song made parts of it unreadable
    (chmod 000), so a later run is never blocked by leftovers."""
    if not folder.exists() and not folder.is_symlink():
        return
    if folder.is_symlink() or not folder.is_dir():
        folder.unlink()
        return
    for root, dirs, _files in os.walk(folder):  # make every folder enterable before deleting
        for d in dirs:
            p = os.path.join(root, d)
            if not os.path.islink(p):
                os.chmod(p, 0o700)
    os.chmod(folder, 0o700)
    shutil.rmtree(folder)


def take(src: Path, dest: Path, limit: int = 50_000_000) -> bool:
    """Move a result of a LilyPond run (sandboxed or not) to its place, safely.

    Code in the song may have left a symlink (to ~/.ssh/…), a FIFO or a huge file instead of
    the PDF/SVG/MIDI. Only a regular file, opened without following links and up to `limit`
    bytes, is copied; anything else is refused (and the caller treats the run as failed)."""
    try:
        st = os.lstat(src)
    except OSError:
        return False
    if not stat.S_ISREG(st.st_mode) or st.st_size > limit:
        return False
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0)
    try:
        fd = os.open(src, flags)
    except OSError:
        return False
    with os.fdopen(fd, "rb") as f:
        data = f.read(limit + 1)
    if len(data) > limit:
        return False
    # own name per process and thread: two runs of the same song must not share the part file
    tmp = dest.with_name(f".{dest.name}.{os.getpid()}-{threading.get_ident()}.part")
    tmp.write_bytes(data)
    tmp.replace(dest)
    return True


def wrap(argv: list[str], writable: Path, readable: list[Path] | tuple[Path, ...] = ()) -> list[str]:
    """argv as given, run inside the sandbox if there is one. Only `writable` may be written,
    and besides the system only `readable` (and LilyPond itself) can be read."""
    active, _ = status()
    if not active:
        return [str(a) for a in argv]
    return [*_base(_bwrap() or "bwrap", writable, readable), *(str(a) for a in argv)]
