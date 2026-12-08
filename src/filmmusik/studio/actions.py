"""What Claude may do in the studio chat besides reading and writing songs: a few fixed
actions with checked parameters. There is no shell: every action starts exactly one program
with an argument list we build ourselves (no `bash -c`, nothing to parse, nothing to escape).

    render_song(song, lufs?)        uv run render <song>        (MP3 + PDF)
    check_setup()                   uv run check --no-download
    save_take(song, message)        git add + git commit of songs/<song>.ly only
                                    (a film's song: plus its songs/<film>/film.md)
    song_history(song?, count?)     git log of one song or of songs/
    song_diff(song, revision?)      git diff of one song (against a version, or unsaved changes)
    old_song_version(song, revision) git show <revision>:songs/<song>.ly

`song` is a song ID: `band` or, for a song of a film, `nachtwald/01-vorspann`.
Each returns (ok, text); chat.py turns them into tools for the Agent SDK.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

from .. import tools
from ..tools import FILM_NOTES, ROOT, SONGS, film_of
from . import library

# HEAD, HEAD~3, HEAD^, or a commit id (4–40 hex digits); never something git reads as an option
REVISION = re.compile(r"^(?:HEAD|[0-9a-f]{4,40})(?:~\d{1,3}|\^{1,3})?$")
MAX_OUT = 12_000
Result = tuple[bool, str]


def _env() -> dict[str, str]:
    # nothing from the starting shell that steers git elsewhere (GIT_DIR, GIT_WORK_TREE, GIT_CONFIG_*…)
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update({"PYTHONIOENCODING": "utf-8", "PYTHONUNBUFFERED": "1", "GIT_TERMINAL_PROMPT": "0",
                "GIT_PAGER": "cat", "PAGER": "cat", "LC_ALL": "C.UTF-8"})
    return env


def _call(argv: list[str], timeout: int) -> tuple[int, str, str]:
    try:
        r = subprocess.run(argv, check=False, cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=timeout, env=_env(), stdin=subprocess.DEVNULL)
    except FileNotFoundError:
        return 127, "", f"{argv[0]} ist auf diesem Computer nicht installiert."
    except subprocess.TimeoutExpired:
        return 124, "", "Das hat zu lange gedauert und wurde abgebrochen."
    return r.returncode, r.stdout or "", r.stderr or ""


def _run(argv: list[str], timeout: int = 300) -> tuple[int, str]:
    """Exit code and stdout + stderr, shortened (keeps the end, where the result is)."""
    code, out, err = _call(argv, timeout)
    out = out + (("\n" + err) if err.strip() else "")
    if len(out) > MAX_OUT:
        out = "…(gekürzt)…\n" + out[-MAX_OUT:]
    return code, out.strip()


def _git(*args: str) -> tuple[int, str]:
    return _run(["git", "-c", "core.pager=cat", *args], timeout=60)


def song_problem(song: Any) -> str | None:
    if not isinstance(song, str) or not library.ID_RE.fullmatch(song):
        return ("Songname: nur der Name ohne Endung, z. B. „band“, bei einem Film mit Film davor, "
                "z. B. „nachtwald/01-vorspann“ (klein, ohne Umlaute und Leerzeichen).")
    # exactly as on disk (Band ≠ band, also on file systems that ignore case)
    if song not in {tools.song_id(p) for p in tools.all_songs()}:
        where = f"songs/{film_of(song)}/" if film_of(song) else "songs/"
        return f"Den Song „{song}“ gibt es nicht in {where}."
    return None


def take_paths(song: str) -> list[str]:
    """What save_take commits: the song, and for a film's song also its film.md (if there)."""
    paths = [f"songs/{song}.ly"]
    film = film_of(song)
    notes = SONGS / film / FILM_NOTES if film else None
    if notes and notes.is_file() and not notes.is_symlink():
        paths.append(f"songs/{film}/{FILM_NOTES}")
    return paths


def problem(action: str, args: dict[str, Any]) -> str | None:
    """None if the arguments are fine, else why not (for Claude). Checked before the tool runs."""
    if action == "check_setup":
        return None
    song = args.get("song")
    if action == "song_history" and song in (None, ""):
        pass
    elif p := song_problem(song):
        return p
    if action == "render_song":
        lufs = args.get("lufs")
        if lufs is not None and not (type(lufs) in (int, float) and -30 <= lufs <= -6):
            return "lufs: eine Zahl zwischen -30 und -6 (Standard -16)."
    elif action == "save_take":
        msg = args.get("message")
        if not isinstance(msg, str) or not msg.strip() or len(msg) > 500 or "\x00" in msg:
            return "message: kurze Beschreibung, was sich geändert hat (höchstens 500 Zeichen)."
    elif action == "song_history":
        count = args.get("count", 10)
        if type(count) is not int or not 1 <= count <= 50:
            return "count: eine ganze Zahl von 1 bis 50."
    elif action in ("song_diff", "old_song_version"):
        rev = args.get("revision")
        if rev in (None, "") and action == "song_diff":
            return None
        if not isinstance(rev, str) or not REVISION.fullmatch(rev):
            return "revision: HEAD, HEAD~2 oder eine Commit-Nummer aus song_history (z. B. 3f2a9c1)."
    elif action not in ("song_history",):
        return f"Unbekanntes Studio-Werkzeug {action}."
    return None


def render_song(song: str, lufs: float | None = None) -> Result:
    argv = [sys.executable, "-m", "filmmusik.render", song]
    if lufs is not None:
        argv += ["--lufs", str(lufs)]
    code, out = _run(argv)
    return code == 0, out or ("fertig" if code == 0 else "Fehler beim Rendern")


def check_setup() -> Result:
    code, out = _run([sys.executable, "-m", "filmmusik.check", "--no-download"], timeout=120)
    return code == 0, out


def _is_repo() -> bool:
    """A git repo of its own at ROOT, not some repo further up (a home folder kept in git)."""
    code, out, _ = _call(["git", "rev-parse", "--show-toplevel"], timeout=60)  # stdout only
    try:
        return code == 0 and Path(out.strip()).resolve() == Path(ROOT).resolve()
    except OSError:
        return False


NO_GIT = "Hier gibt es keinen Git-Verlauf (kein Git installiert oder kein Git-Ordner). Sichern entfällt."
NOTHING_NEW = "Nichts Neues zu sichern: der Song ist schon so gespeichert."


def save_take(song: str, message: str) -> Result:
    if not _is_repo():
        return True, NO_GIT
    paths = take_paths(song)
    if not _git("status", "--porcelain", "--untracked-files=all", "--", *paths)[1].strip():
        return True, NOTHING_NEW
    code, out = _git("add", "--", *paths)
    if code:
        return False, out
    # a fresh computer may have no git name yet: then sign as the studio instead of failing
    who = []
    if not _git("config", "user.name")[1].strip():
        who += ["-c", "user.name=Klangbrücke-Studio"]
    if not _git("config", "user.email")[1].strip():
        who += ["-c", "user.email=studio@localhost"]
    # only this song (and its film.md), even if other files are staged
    code, out = _git(*who, "commit", "-m", message.strip(), "--", *paths)
    return code == 0, out


def song_history(song: str | None = None, count: int = 10) -> Result:
    if not _is_repo():
        return True, NO_GIT
    path = f"songs/{song}.ly" if song else "songs/"
    code, out = _git("log", f"-n{count}", "--date=format:%d.%m.%Y %H:%M", "--format=%h  %ad  %s", "--", path)
    return code == 0, out or "Noch keine gesicherten Versionen."


def song_diff(song: str, revision: str | None = None) -> Result:
    if not _is_repo():
        return True, NO_GIT
    args = ["diff", "--no-ext-diff", "--no-textconv"] + ([revision] if revision else []) + ["--", f"songs/{song}.ly"]
    code, out = _git(*args)
    return code == 0, out or "Keine Unterschiede."


def old_song_version(song: str, revision: str) -> Result:
    """The song text exactly as it was: stdout only, never shortened (Claude may write it back)."""
    if not _is_repo():
        return True, NO_GIT
    code, out, err = _call(["git", "-c", "core.pager=cat", "show", "--no-textconv", f"{revision}:songs/{song}.ly"],
                           timeout=60)
    if code:
        return False, err.strip() or "Diese Version gibt es nicht."
    if len(out) > 200_000:
        return False, "Diese Version ist zu groß zum Anzeigen."
    return True, out


ACTIONS = {
    "render_song": render_song,
    "check_setup": check_setup,
    "save_take": save_take,
    "song_history": song_history,
    "song_diff": song_diff,
    "old_song_version": old_song_version,
}


def run(action: str, args: dict[str, Any]) -> Result:
    """Check, then run. Unknown keys are ignored."""
    reason = problem(action, args)
    if reason:
        return False, reason
    fn = ACTIONS[action]
    names = fn.__code__.co_varnames[: fn.__code__.co_argcount]
    return fn(**{k: args[k] for k in names if k in args and args[k] not in (None, "")})
