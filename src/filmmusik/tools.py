"""Find (and where possible download) the programs the pipeline needs.

Works on Windows, macOS and Linux:
- LilyPond and ffmpeg come as pip packages (installed by `uv sync`).
- FluidSynth: on Windows it is downloaded automatically into `tools/`;
  on macOS/Linux it comes from Homebrew / the package manager.
- SoundFont: downloaded once into `soundfonts/`.
"""

from __future__ import annotations

import contextlib
import os
import platform
import re
import shutil
import sys
import unicodedata
import urllib.request
import zipfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any

# Repo root: src/filmmusik/tools.py -> ../../  (works no matter where you run `uv run` from)
ROOT = Path(__file__).resolve().parents[2]
SONGS = ROOT / "songs"
OUT = ROOT / "output"
SF_DIR = ROOT / "soundfonts"
TOOLS = ROOT / "tools"

IS_WIN = sys.platform == "win32"
IS_MAC = sys.platform == "darwin"

# Free General-MIDI SoundFont (GeneralUser GS License v2.0, redistributable)
SF_NAME = "GeneralUser-GS.sf2"
SF_URL = "https://github.com/mrbumpy409/GeneralUser-GS/raw/main/GeneralUser-GS.sf2"
SYSTEM_SF = [
    Path("/usr/share/sounds/sf2/FluidR3_GM.sf2"),
    Path("/usr/share/soundfonts/FluidR3_GM.sf2"),
    Path("/opt/homebrew/share/soundfonts/default.sf2"),
]

# FluidSynth for Windows: self-contained zip from the official GitHub releases
FS_VERSION = "2.6.3"
FS_WIN_ARCH = {"AMD64": "win10-x64", "x86": "win10-x86", "ARM64": "win11-arm64"}
FS_URL = "https://github.com/FluidSynth/fluidsynth/releases/download/v{v}/fluidsynth-v{v}-{a}-cpp11.zip"

# GUI apps on macOS (Claude Desktop) often don't have Homebrew in PATH
EXTRA_BIN = [Path("/opt/homebrew/bin"), Path("/usr/local/bin")]


class ToolError(Exception):
    """A tool is missing; the message says in plain German what to do."""


def setup_console() -> None:
    """Windows consoles default to cp1252; we print umlauts and emoji."""
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except AttributeError:
            pass


def rel(p: Path) -> str:
    try:
        return str(p.relative_to(ROOT))
    except ValueError:
        return str(p)


def download(url: str, dest: Path, what: str) -> None:
    print(f"  Lade {what} herunter (einmalig) ...", flush=True)
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(dest.name + ".part")
    try:
        urllib.request.urlretrieve(url, tmp)
        tmp.replace(dest)
    finally:
        tmp.unlink(missing_ok=True)


# --- LilyPond, ffmpeg (pip packages) -----------------------------------


def lilypond_exe() -> str:
    try:
        import lilypond
    except ImportError as e:
        raise ToolError("LilyPond fehlt. Im Repo-Ordner `uv sync` ausführen.") from e
    return str(lilypond.executable())


def ffmpeg_exe() -> str:
    try:
        import imageio_ffmpeg
    except ImportError as e:
        raise ToolError("ffmpeg fehlt. Im Repo-Ordner `uv sync` ausführen.") from e
    return imageio_ffmpeg.get_ffmpeg_exe()


# --- FluidSynth --------------------------------------------------------


def _fs_windows(auto: bool) -> Path | None:
    exe = next(TOOLS.glob("fluidsynth*/bin/fluidsynth.exe"), None)
    if exe or not auto:
        return exe
    arch = FS_WIN_ARCH.get(platform.machine(), "win10-x64")
    url = FS_URL.format(v=FS_VERSION, a=arch)
    z = TOOLS / f"fluidsynth-{FS_VERSION}.zip"
    download(url, z, f"FluidSynth {FS_VERSION} ({arch}, ca. 3 MB)")
    with zipfile.ZipFile(z) as f:
        f.extractall(TOOLS)
    z.unlink()
    return next(TOOLS.glob("fluidsynth*/bin/fluidsynth.exe"), None)


def fluidsynth_exe(auto: bool = True) -> str:
    """Path to fluidsynth. On Windows it is fetched automatically if missing."""
    exe = shutil.which("fluidsynth")
    if exe:
        return exe
    if IS_WIN:
        p = _fs_windows(auto)
        if p:
            return str(p)
    for d in EXTRA_BIN:
        if (d / "fluidsynth").exists():
            return str(d / "fluidsynth")
    if IS_MAC:
        raise ToolError(
            "FluidSynth fehlt. Auf dem Mac im Terminal: `brew install fluid-synth`\n"
            "  (Homebrew selbst gibt es auf https://brew.sh, braucht einmal das Admin-Passwort.)"
        )
    if IS_WIN:
        raise ToolError(
            "FluidSynth konnte nicht automatisch geladen werden.\n"
            f"  Von Hand: {FS_URL.format(v=FS_VERSION, a='win10-x64')} herunterladen\n"
            f"  und in den Ordner {TOOLS} entpacken."
        )
    raise ToolError("FluidSynth fehlt. Linux: `sudo apt install fluidsynth` (oder dnf/pacman).")


# --- SoundFont ---------------------------------------------------------


def soundfont(explicit: Path | None = None, auto: bool = True) -> Path:
    if explicit:
        if not explicit.exists():
            raise ToolError(f"SoundFont nicht gefunden: {explicit}")
        return explicit
    preferred = SF_DIR / SF_NAME
    if preferred.exists():
        return preferred
    local = sorted(SF_DIR.glob("*.sf[23]"))
    if local:
        return local[0]
    if auto:
        try:
            download(SF_URL, preferred, f"SoundFont {SF_NAME} (ca. 30 MB)")
            with preferred.open("rb") as f:
                if f.read(4) != b"RIFF":
                    preferred.unlink()
                    raise ValueError("keine SoundFont-Datei")
            return preferred
        except Exception as e:  # noqa: BLE001
            print(f"  Download fehlgeschlagen ({e}).")
    for p in SYSTEM_SF:
        if p.exists():
            return p
    raise ToolError(
        f"Kein SoundFont. Lade {SF_URL}\n  herunter und lege die Datei in den Ordner {SF_DIR}"
    )


# --- songs and films ---------------------------------------------------
#
# A song ID is the song's path under songs/ without `.ly`, always written with "/":
# `band` (songs/band.ly, a loose song) or `nachtwald/01-vorspann` (a song of the film
# `nachtwald`). One folder level at most. A film folder may hold a film.md (optional).
# Output mirrors the ID: output/<id>.mp3 and .pdf, so a film's music lands in output/<film>/.

SONG_NAME = r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}"
FILM_NAME = r"[a-z0-9][a-z0-9-]{0,47}"  # also a folder name in output/: plain ASCII, never ".studio"
NAME_RE = re.compile(rf"^{SONG_NAME}\Z")  # \Z: no newline at the end
FILM_RE = re.compile(rf"^{FILM_NAME}\Z")
SONG_ID_RE = re.compile(rf"^(?:{FILM_NAME}/)?{SONG_NAME}\Z")
FILM_NOTES = "film.md"
FILM_NOTES_MAX = 20_000  # bytes; a film description, not a novel


def key(sid: str) -> str:
    """Flat, unique form of an ID for file names and URLs: `nachtwald~01-vorspann`."""
    return sid.replace("/", "~")


def from_key(k: str) -> str:
    return k.replace("~", "/", 1)


def film_of(sid: str) -> str | None:
    return sid.split("/", 1)[0] if "/" in sid else None


def song_id(p: Path) -> str:
    """`songs/nachtwald/01-vorspann.ly` -> `nachtwald/01-vorspann` (with "/" on Windows too).

    A file outside songs/ (or deeper than one folder) keeps its plain stem, as before."""
    try:
        sid = p.resolve().relative_to(SONGS.resolve()).with_suffix("").as_posix()
    except (OSError, ValueError):
        return p.stem
    return sid if SONG_ID_RE.match(sid) else p.stem


def song_file(sid: str) -> Path | None:
    """`songs/<id>.ly` for a valid ID, if it exists as a real file in a real film folder."""
    if not isinstance(sid, str) or not SONG_ID_RE.match(sid):
        return None
    film = film_of(sid)
    if film and not _is_film_dir(SONGS / film):
        return None
    p = SONGS / f"{sid}.ly"
    return p if p.is_file() else None


def _is_film_dir(d: Path) -> bool:
    # no symlinked folders: everything a song can touch stays inside the repo
    return bool(FILM_RE.match(d.name)) and d.is_dir() and not d.is_symlink()


def film_dirs() -> list[Path]:
    if not SONGS.is_dir():
        return []
    return sorted(d for d in SONGS.iterdir() if _is_film_dir(d))


def _songs_in(folder: Path) -> list[Path]:
    return [p for p in folder.glob("*.ly") if NAME_RE.match(p.stem) and p.is_file()]


def all_songs() -> list[Path]:
    """Loose songs first (songs/*.ly), then the songs of each film (songs/<film>/*.ly)."""
    if not SONGS.is_dir():
        return []
    loose = sorted(_songs_in(SONGS))
    return loose + [p for d in film_dirs() for p in sorted(_songs_in(d))]


def film_songs(film: str) -> list[Path]:
    d = SONGS / film
    return sorted(_songs_in(d)) if _is_film_dir(d) else []


def read_film_notes(film: str) -> str | None:
    """The text of songs/<film>/film.md, or None (missing, a link, or not a film)."""
    d = SONGS / film
    p = d / FILM_NOTES
    if not _is_film_dir(d) or p.is_symlink() or not p.is_file():
        return None
    try:
        with p.open("rb") as f:
            return f.read(FILM_NOTES_MAX).decode("utf-8", errors="replace")
    except OSError:
        return None


def film_info(film: str) -> dict:
    """Name, title (first `# ` line of film.md) and a short summary (first paragraph)."""
    text = read_film_notes(film)
    title, para = None, []
    for line in (text or "").splitlines():
        s = line.strip()
        if s.startswith("# ") and title is None:
            title = s[2:].strip()
        elif not s or s.startswith(("#", "-", "*", ">", "|")):
            if para:
                break
        else:
            para.append(s)
    summary = " ".join(para)
    if len(summary) > 240:
        summary = summary[:239].rstrip() + "…"
    return {"name": film, "title": title or film, "notes": text is not None, "summary": summary}


def films() -> list[dict]:
    return [film_info(d.name) for d in film_dirs()]


# --- a new film (studio: "+ Neuer Film") -------------------------------------
#
# Everything the child enters is optional: no title -> "Film 1" in songs/film-1/.
# What is not decided yet says "noch offen"; Claude fills it in with the first piece.

FILM_TITLE_MAX = 60
FILM_ABOUT_MAX = 600
FILM_MOODS_MAX = 5
FILM_MOOD_MAX = 20
FILM_SLUG_MAX = 40  # plus "-999" still fits FILM_NAME (48)
OPEN = "noch offen"
ABOUT_OPEN = "Noch offen. Du kannst das hier oder im Chat ergänzen, wenn du magst, musst aber nicht."
_FOLD = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "Ä": "Ae", "Ö": "Oe", "Ü": "Ue", "ß": "ss"})
_MOOD_RE = re.compile(r"[^\W\d_]+(?:[ -][^\W\d_]+)*")  # letters (umlauts too), single spaces or "-"


def ascii_fold(s: str) -> str:
    """`Größe Ärger` -> `Groesse Aerger`: umlauts spelled out, everything else plain ASCII."""
    return unicodedata.normalize("NFKD", s.translate(_FOLD)).encode("ascii", "ignore").decode()


def film_slug(title: str) -> str:
    """`Die Nacht im Wald!` -> `die-nacht-im-wald` (a folder name; `film` if nothing is left)."""
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_fold(title).lower()).strip("-")
    return slug[:FILM_SLUG_MAX].rstrip("-") or "film"


def _film_name_free(name: str) -> bool:
    # like the chat's rule: a film may not be named like a loose song (render <name> would be ambiguous)
    return (bool(FILM_RE.match(name)) and not os.path.lexists(SONGS / name)
            and not os.path.lexists(SONGS / f"{name}.ly"))


def _film_names(title: str) -> Iterator[str]:
    if title:
        base, first = film_slug(title), 2
        yield base
    else:
        base, first = "film", 1
    for n in range(first, 1000):
        yield f"{base}-{n}"


def new_film_name(title: str) -> str:
    """The first free folder: `die-nacht-im-wald`, `die-nacht-im-wald-2` …; without title `film-1` …"""
    name = next((n for n in _film_names(title) if _film_name_free(n)), None)
    if name is None:
        raise ValueError("Es gibt schon sehr viele Filme mit diesem Namen. Nimm einen anderen Titel.")
    return name


def _one_line(text: Any, limit: int) -> str:
    """Plain text on one line: control characters and line breaks become spaces."""
    if not isinstance(text, str):
        return ""
    s = " ".join("".join(c if c.isprintable() else " " for c in text).split())
    return s[:limit].rstrip()


def _clean_moods(moods: Any) -> list[str]:
    out: list[str] = []
    for m in moods if isinstance(moods, list) else []:
        m = _one_line(m, 200)
        if m and len(m) <= FILM_MOOD_MAX and _MOOD_RE.fullmatch(m) and m not in out:
            out.append(m)
    return out[:FILM_MOODS_MAX]


def film_notes_text(title: str, about: str = "", moods: list[str] | None = None) -> str:
    """The film.md a new film starts with (template as in AGENTS.md, „Filme“)."""
    return (f"# {title}\n\n"
            f"## Worum geht es?\n{about or ABOUT_OPEN}\n\n"
            "## Klang für alle Stücke\n"
            f"- Grundstimmung: {', '.join(moods or []) or OPEN}\n"
            f"- Besetzung: {OPEN}\n"
            f"- Tonart und Tempo: {OPEN}\n")


def create_film(title: Any = "", about: Any = "", moods: Any = None) -> dict:
    """Make songs/<film>/ with its film.md. Every field may be empty. Returns film_info().

    Raises ValueError (with a text for the child) only if nothing could be made."""
    title, about = _one_line(title, FILM_TITLE_MAX), _one_line(about, FILM_ABOUT_MAX)
    clean_moods = _clean_moods(moods)
    for name in _film_names(title):
        if not _film_name_free(name):
            continue
        folder = SONGS / name
        try:
            folder.mkdir(parents=True)
        except FileExistsError:
            continue  # someone was faster: take the next name
        except OSError as e:
            raise ValueError("Der Film ließ sich gerade nicht anlegen. Frag bitte einen Erwachsenen.") from e
        shown = title or f"Film {name.rsplit('-', 1)[1]}"
        try:
            with (folder / FILM_NOTES).open("x", encoding="utf-8", newline="\n") as f:
                f.write(film_notes_text(shown, about, clean_moods))
        except OSError as e:
            with contextlib.suppress(OSError):
                folder.rmdir()
            raise ValueError("Der Film ließ sich gerade nicht anlegen. Frag bitte einen Erwachsenen.") from e
        return film_info(name)
    raise ValueError("Es gibt schon sehr viele Filme mit diesem Namen. Nimm einen anderen Titel.")


# --- misc --------------------------------------------------------------


def open_file(p: Path) -> None:
    """Open a file with the default app (music player, PDF viewer)."""
    if IS_WIN:
        os.startfile(p)  # type: ignore[attr-defined]  # noqa: S606
    elif IS_MAC:
        os.spawnlp(os.P_NOWAIT, "open", "open", str(p))
    elif shutil.which("xdg-open"):
        os.spawnlp(os.P_NOWAIT, "xdg-open", "xdg-open", str(p))
