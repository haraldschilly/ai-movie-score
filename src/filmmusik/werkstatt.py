"""Die Werkstatt: der Verlauf der Musik, getrennt vom Code.

The code repo (what goes to GitHub) holds the program, the example songs and the test film. It
ignores every other song (.gitignore: songs/*). Their history lives in a second git repository
instead, one that never leaves this computer (no remote, nothing to push):

    .werkstatt/     its git folder (the code repo ignores it)
    songs/          its work tree: paths in it are band.ly, nachtwald/01-vorspann.ly

It opens by itself on first use and takes every song as it is then ("Werkstatt eröffnet"), so even
the first change has a version to go back to. It needs git, but no cloned repo: a project
downloaded as a ZIP gets a history too.

    uv run sichern <song> "<was sich geändert hat>"   save a song (and its film's film.md)
    uv run verlauf [<song>]                           the saved versions
    uv run verlauf <song> <version>                   the song as it was then

The studio tools (studio/actions.py) call the same functions.
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

from . import tools
from .tools import FILM_NOTES, film_of

GIT_DIR = ".werkstatt"  # next to songs/
# HEAD, HEAD~3, HEAD^, or a commit id (4–40 hex digits); never something git reads as an option
REVISION = re.compile(r"^(?:HEAD|[0-9a-f]{4,40})(?:~\d{1,3}|\^{1,3})?$")
MAX_OUT = 12_000
# the werkstatt keeps songs and film notes, nothing else (stray files, editor backups)
EXCLUDE = "*\n!*/\n!*.ly\n!film.md\n"
OPENED = "Werkstatt eröffnet: alle Songs, wie sie da waren"

NO_GIT = "Git ist auf diesem Computer nicht installiert, darum gibt es keinen Verlauf. Sichern entfällt."
NOTHING_NEW = "Nichts Neues zu sichern: der Song ist schon so gespeichert."
NO_VERSIONS = "Noch keine gesicherten Versionen."
Result = tuple[bool, str]


def git_dir() -> Path:
    return tools.SONGS.parent / GIT_DIR


def _env() -> dict[str, str]:
    # nothing from the starting shell that steers git elsewhere (GIT_DIR, GIT_WORK_TREE, GIT_CONFIG_*…)
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update({"GIT_TERMINAL_PROMPT": "0", "GIT_PAGER": "cat", "PAGER": "cat", "LC_ALL": "C.UTF-8"})
    return env


def _call(*args: str, timeout: int = 60) -> tuple[int, str, str]:
    """git in the werkstatt: run in songs/ with relative paths (robust with spaces and umlauts)."""
    songs = tools.SONGS
    argv = ["git", f"--git-dir={os.path.relpath(git_dir(), songs)}", "--work-tree=.",
            "-c", "core.pager=cat", "-c", "commit.gpgsign=false", *args]
    try:
        r = subprocess.run(argv, check=False, cwd=songs, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=timeout, env=_env(), stdin=subprocess.DEVNULL)
    except FileNotFoundError:
        return 127, "", NO_GIT
    except subprocess.TimeoutExpired:
        return 124, "", "Das hat zu lange gedauert und wurde abgebrochen."
    except OSError as e:  # songs/ missing, …
        return 1, "", str(e)
    return r.returncode, r.stdout or "", r.stderr or ""


def _git(*args: str) -> tuple[int, str]:
    """Exit code and stdout + stderr, shortened (keeps the end, where the result is)."""
    code, out, err = _call(*args)
    out = out + (("\n" + err) if err.strip() else "")
    if len(out) > MAX_OUT:
        out = "…(gekürzt)…\n" + out[-MAX_OUT:]
    return code, out.strip()


def _who() -> list[str]:
    """A fresh computer may have no git name yet: then sign as the studio instead of failing."""
    who = []
    if not _git("config", "user.name")[1].strip():
        who += ["-c", "user.name=Klangbrücke-Studio"]
    if not _git("config", "user.email")[1].strip():
        who += ["-c", "user.email=studio@localhost"]
    return who


def _has_versions() -> bool:
    return _call("rev-parse", "--verify", "-q", "HEAD")[0] == 0


def open_werkstatt(leave: list[str] | None = None) -> str | None:
    """Make sure the werkstatt exists. None if it does, else why not (for the child or Claude).

    It opens with every song as it is; `leave` (the take being saved right now) stays out, so the
    take keeps its own message instead of disappearing into the opening."""
    if (git_dir() / "HEAD").is_file():
        return None
    if not tools.SONGS.is_dir():
        return "Es gibt noch keinen Ordner songs/."
    code, out, err = _call("-c", "init.defaultBranch=main", "init", "-q")
    if code:
        return NO_GIT if code == 127 else (err or out).strip()
    _call("config", "--unset", "core.worktree")  # no absolute path: the project folder may move
    (git_dir() / "info").mkdir(exist_ok=True)
    (git_dir() / "info" / "exclude").write_text(EXCLUDE, encoding="utf-8")
    _call("add", "-A", "--", ".", *(f":(exclude){p}" for p in leave or []))
    if _call("diff", "--cached", "--quiet")[0]:  # songs there: take them as they are
        code, out = _git(*_who(), "commit", "-q", "-m", OPENED)
        if code:
            return out
    return None


# --- what the studio tools and the commands do -----------------------------------------------

def message_problem(message: object) -> str | None:
    if not isinstance(message, str) or not message.strip() or len(message) > 500 or "\x00" in message:
        return "message: kurze Beschreibung, was sich geändert hat (höchstens 500 Zeichen)."
    return None


def take_paths(song: str) -> list[str]:
    """What a take holds: the song, and for a film's song also its film.md (if there)."""
    paths = [f"{song}.ly"]
    film = film_of(song)
    notes = tools.SONGS / film / FILM_NOTES if film else None
    if notes and notes.is_file() and not notes.is_symlink():
        paths.append(f"{film}/{FILM_NOTES}")
    return paths


def _save(paths: list[str], message: str) -> Result:
    if why := open_werkstatt(leave=paths):
        return why == NO_GIT, why
    if not _git("status", "--porcelain", "--untracked-files=all", "--", *paths)[1].strip():
        return True, NOTHING_NEW
    code, out = _git("add", "--", *paths)
    if code:
        return False, out
    # only these files, even if something else is staged
    code, out = _git(*_who(), "commit", "-m", message.strip(), "--", *paths)
    return code == 0, out


def save(song: str, message: str) -> Result:
    return _save(take_paths(song), message)


def history(song: str | None = None, count: int = 10) -> Result:
    if why := open_werkstatt():
        return why == NO_GIT, why
    if not _has_versions():
        return True, NO_VERSIONS
    args = ["log", f"-n{count}", "--date=format:%d.%m.%Y %H:%M", "--format=%h  %ad  %s"]
    code, out = _git(*args, *(["--", f"{song}.ly"] if song else []))
    return code == 0, out or NO_VERSIONS


def diff(song: str, revision: str | None = None) -> Result:
    if why := open_werkstatt():
        return why == NO_GIT, why
    if not _has_versions():
        return True, NO_VERSIONS
    args = ["diff", "--no-ext-diff", "--no-textconv", *([revision] if revision else []), "--", f"{song}.ly"]
    code, out = _git(*args)
    return code == 0, out or "Keine Unterschiede."


def old_version(song: str, revision: str) -> Result:
    """The song text exactly as it was: stdout only, never shortened (Claude may write it back)."""
    if why := open_werkstatt():
        return why == NO_GIT, why
    code, out, err = _call("show", "--no-textconv", f"{revision}:{song}.ly")
    if code:
        return False, "Diese Version gibt es nicht." if code == 128 else err.strip()
    if len(out) > 200_000:
        return False, "Diese Version ist zu groß zum Anzeigen."
    return True, out


# --- uv run sichern / uv run verlauf ----------------------------------------------------------

def _songs(arg: str) -> list[str]:
    """Song IDs for an argument as `render` takes it: band, nachtwald/01-vorspann, songs/band.ly,
    a name that only one film has, or a whole film. (render is imported here, not for the studio.)"""
    from .render import SongError, resolve_songs

    if any(c in arg for c in "*?["):
        raise SongError("Hier bitte einen Song oder einen Film angeben, kein Muster.")
    return [tools.song_id(p) for p in resolve_songs([arg])]


def sichern_main(argv: list[str] | None = None) -> None:
    tools.setup_console()
    ap = argparse.ArgumentParser(
        prog="sichern", allow_abbrev=False,
        description="Sichert einen Song (im Film mit seiner film.md) im Verlauf der Werkstatt. "
                    "Der Verlauf bleibt auf diesem Computer.")
    ap.add_argument("song", help="z. B. band oder nachtwald/01-vorspann; ein Filmname sichert den ganzen Film")
    ap.add_argument("nachricht", help='was sich geändert hat, z. B. "band: schneller (Tempo 120)"')
    a = ap.parse_args(argv)
    from .render import SongError

    try:
        songs = _songs(a.song)
    except SongError as e:
        sys.exit(f"Fehler: {e}")
    if why := message_problem(a.nachricht):
        sys.exit(f"Fehler: {why.removeprefix('message: ')}")
    ok, text = _save(list(dict.fromkeys(p for s in songs for p in take_paths(s))), a.nachricht)
    print(text)
    if not ok:
        sys.exit(1)


def verlauf_main(argv: list[str] | None = None) -> None:
    tools.setup_console()
    ap = argparse.ArgumentParser(
        prog="verlauf", allow_abbrev=False,
        description="Zeigt die gesicherten Versionen aus der Werkstatt. Mit Version: den Song, wie er damals war.")
    ap.add_argument("song", nargs="?", help="z. B. band oder nachtwald/01-vorspann; leer = alle Songs")
    ap.add_argument("version", nargs="?", help="Nummer aus der Liste (z. B. 3f2a9c1) oder HEAD~1")
    ap.add_argument("-n", "--anzahl", type=int, default=10, help="wie viele Versionen (Standard 10)")
    a = ap.parse_args(argv)
    from .render import SongError

    song = None
    if a.song:
        try:
            found = _songs(a.song)
        except SongError as e:
            sys.exit(f"Fehler: {e}")
        if len(found) != 1:
            example = f", z. B. {found[0]}" if found else ""
            sys.exit(f"Fehler: {a.song} ist ein Film. Nimm einen Song daraus{example}.")
        song = found[0]
    if a.version is not None:
        if not REVISION.fullmatch(a.version):
            sys.exit("Fehler: Version ist eine Nummer aus `uv run verlauf <song>` (z. B. 3f2a9c1) oder HEAD~1.")
        ok, text = old_version(song, a.version)
        if ok:
            sys.stdout.write(text)  # exactly the file, to read or to write back
        else:
            print(text)
    else:
        ok, text = history(song, max(1, min(a.anzahl, 200)))
        print(text)
    if not ok:
        sys.exit(1)
