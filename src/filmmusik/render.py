"""Render LilyPond songs to sheet music (PDF) and a mastered MP3.

    uv run render                      # alle Songs in songs/, auch die in Film-Ordnern
    uv run render verfolgung           # songs/verfolgung.ly (Endung und Ordner optional)
    uv run render nachtwald            # alle Stücke des Films songs/nachtwald/
    uv run render nachtwald/01-vorspann
    uv run render songs/*.ly --open    # danach MP3 abspielen
    Optionen: --soundfont PATH, --lufs -16, --open

Pipeline per song (<id> = `band` or `nachtwald/01-vorspann`, see tools.song_id):
    lilypond  ->  output/<id>.pdf + MIDI
    fluidsynth (SoundFont)  ->  WAV, 48 kHz
    ffmpeg: trim trailing silence, measure loudness (EBU R128),
            raise gain to target LUFS, limiter at about -2 dBFS  ->  output/<id>.mp3
"""

from __future__ import annotations

import argparse
import contextlib
import glob
import os
import re
import subprocess
import sys
import time
from collections.abc import Iterator
from pathlib import Path

from . import sandbox
from .lysafe import UnsafeLy, check_source
from .tools import (
    FILM_RE,
    OUT,
    ROOT,
    SONGS,
    ToolError,
    all_songs,
    ffmpeg_exe,
    film_songs,
    fluidsynth_exe,
    from_key,
    key,
    lilypond_exe,
    open_file,
    rel,
    setup_console,
    song_id,
    soundfont,
)

LIMIT = 0.79  # limiter ceiling, linear (= about -2 dBFS)
TRIM = "highpass=f=30,areverse,silenceremove=start_periods=1:start_threshold=-60dB,areverse"


class SongError(Exception):
    pass


def run(cmd: list, check: bool = True, **kw) -> subprocess.CompletedProcess:
    # relative paths + cwd=ROOT: avoids trouble with spaces/umlauts in Windows user folders
    return subprocess.run([str(c) for c in cmd], check=check, cwd=ROOT, **kw)


def master_chain(gain_db: float) -> str:
    return f"{TRIM},volume={gain_db:.2f}dB,alimiter=limit={LIMIT}:level=disabled:attack=3:release=60"


def loudness(ffmpeg: str, wav: str, chain: str) -> float:
    r = run([ffmpeg, "-hide_banner", "-nostats", "-i", wav, "-af", f"{chain},ebur128", "-f", "null", "-"],
            capture_output=True, text=True, encoding="utf-8", errors="replace")
    summary = r.stderr[r.stderr.rindex("Summary:"):]
    return float(re.search(r"I:\s+(-?[\d.]+) LUFS", summary).group(1))


def _inside_songs(p: Path) -> bool:
    try:
        return p.resolve().is_relative_to(SONGS.resolve())
    except OSError:
        return False


def _glob(pattern: str) -> list[Path]:
    """A pattern relative to the current folder, the repo or songs/ (first that finds songs).

    PowerShell/cmd don't expand `*`, so render does it. Only .ly files inside songs/ count:
    `*` must not render README.md, and `**/*.ly` not the studio's own settings file."""
    if Path(pattern).is_absolute():
        tries = [glob.glob(pattern, recursive=True)]
    else:
        tries = [glob.glob(pattern, recursive=True)] + [
            [str(base / h) for h in glob.glob(pattern, root_dir=base, recursive=True)] for base in (ROOT, SONGS)
        ]
    for hits in tries:
        found = [Path(h) for h in hits if h.endswith(".ly") and Path(h).is_file() and _inside_songs(Path(h))]
        if found:
            return sorted(found)
    return []


def _film_dir(a: str) -> str | None:
    """`nachtwald`, `nachtwald/`, `songs/nachtwald` (also from another folder) -> `nachtwald`."""
    for c in (SONGS / a, ROOT / a, Path(a)):
        try:
            if c.is_dir() and c.resolve().parent == SONGS.resolve() and FILM_RE.match(c.name):
                return c.name
        except OSError:
            continue
    return None


def _available() -> str:
    return ", ".join(song_id(s) for s in all_songs()) or "noch keine"


def _find(a: str) -> list[Path]:
    cands = [Path(a), ROOT / a, SONGS / a, SONGS / f"{a}.ly"]
    p = next((c for c in cands if c.is_file()), None)
    if p:
        return [p]
    film = _film_dir(a.rstrip("/\\"))
    if film:
        found = film_songs(film)
        if not found:
            raise SongError(f"Im Film {film} gibt es noch keine Songs (Ordner {rel(SONGS / film)}).")
        return found
    # a bare song name that lives in a film folder: fine if there is exactly one
    stem = a.removesuffix(".ly")
    hits = [] if "/" in a or "\\" in a else [s for s in all_songs() if s.stem == stem and "/" in song_id(s)]
    if len(hits) == 1:
        return hits
    if len(hits) > 1:
        raise SongError(f"{a} gibt es in mehreren Filmen: {', '.join(song_id(h) for h in hits)}\n"
                        "  Bitte mit Film angeben, z. B. " + song_id(hits[0]))
    raise SongError(f"Song nicht gefunden: {a}\n  Vorhanden: {_available()}")


def resolve_songs(args: list[str]) -> list[Path]:
    """Accept `songs/x.ly`, `x.ly`, `x`, `film/x`, a film name and globs."""
    if not args:
        found = all_songs()
        if not found:
            raise SongError(f"Keine Songs in {rel(SONGS)}/")
        return [p.resolve() for p in found]
    out: list[Path] = []
    for a in args:
        if any(c in a for c in "*?["):
            hits = _glob(a)
            if not hits:
                raise SongError(f"Nichts gefunden für {a}")
            out += hits
        else:
            out += _find(a)
    return list(dict.fromkeys(p.resolve() for p in out))  # each song once, in order


# PDF straight from Cairo instead of PostScript + Ghostscript: LilyPond runs Ghostscript with
# -dNOSAFER, so any text that reaches the PostScript unescaped could read and write files.
# No point-and-click links either: they hold the absolute path of the song (home folder,
# on Windows the user name), which kids would pass on with every PDF.
LILYPOND_PDF = ["-dbackend=cairo", "--pdf", "-dno-point-and-click"]

LOCK_WAIT = 300  # seconds a second render of the same song waits for the first
LOCK_STALE = 900  # a lock older than this is left over from a killed render


def _lock_is_stale(lock: Path) -> bool:
    try:
        if time.time() - lock.stat().st_mtime > LOCK_STALE:
            return True
        pid = int(lock.read_text(encoding="ascii").strip() or "0")
    except (OSError, ValueError):
        return False  # being written right now; look again in a moment
    if os.name == "nt" or pid <= 0:
        return False  # on Windows os.kill(pid, 0) would terminate the process: rely on the age
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return True
    except OSError:
        return False
    return False


@contextlib.contextmanager
def song_lock(name: str) -> Iterator[None]:
    """One render per song at a time.

    The studio's MASTER ERSTELLEN and Claude's `uv run render` may start the same song
    together; both would write and delete output/<id>.wav and .midi. The second waits.
    `name` is the flat key of the ID (tools.key), so two films may both have a `01-vorspann`.
    """
    OUT.mkdir(exist_ok=True)
    lock = OUT / f".{name}.lock"
    deadline = time.monotonic() + LOCK_WAIT
    told = False
    while True:
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            break
        except FileExistsError:
            if _lock_is_stale(lock):
                lock.unlink(missing_ok=True)
                continue
            if time.monotonic() > deadline:
                raise SongError(f"{from_key(name)} wird schon gerendert (oder {rel(lock)} ist übrig geblieben).") from None
            if not told:
                print("  wartet: dieser Song wird gerade schon gerendert …", flush=True)
                told = True
            time.sleep(0.5)
    try:
        os.write(fd, str(os.getpid()).encode("ascii"))
        os.close(fd)
        yield
    finally:
        lock.unlink(missing_ok=True)


def render(song: Path, sf: Path, lufs: float) -> Path:
    OUT.mkdir(exist_ok=True)
    print(f"\n♪ {rel(song)}", flush=True)
    sid = song_id(song)
    with song_lock(key(sid)):
        return _render(song, sid, sf, lufs)


def _render(song: Path, sid: str, sf: Path, lufs: float) -> Path:
    name = song.stem  # file name inside the work folder
    out = OUT / sid  # output/band or output/nachtwald/01-vorspann (+ .pdf, .mp3 …)
    out.parent.mkdir(parents=True, exist_ok=True)
    base = rel(out).replace("\\", "/")

    # 0) Sicherheit: kein Scheme-Code, kein \include (LilyPond hat kein -dsafe mehr). LilyPond
    #    bekommt genau die geprüften Bytes als Kopie, nicht die Datei, die sich inzwischen
    #    geändert haben könnte; unter Linux läuft es dazu in der Sandbox (sandbox.py).
    work = OUT / f".work-{key(sid)}"
    sandbox.clear(work)
    work.mkdir(parents=True)
    try:
        source = song.read_text(encoding="utf-8", errors="replace")
        try:
            check_source(source)
        except UnsafeLy as e:
            raise SongError(f"{rel(song)}: {e}") from None
        copy = work / song.name
        copy.write_text(source, encoding="utf-8")

        # 1) Noten (PDF) + MIDI
        r = run(sandbox.wrap([lilypond_exe(), *LILYPOND_PDF, "--loglevel=WARN", "-o", rel(work / name), rel(copy)],
                             writable=work),
                check=False, capture_output=True, text=True, encoding="utf-8", errors="replace")
        log = r.stderr.replace(rel(copy), rel(song)).replace(copy.as_posix(), rel(song)).strip()
        if log:
            print(log)
        if r.returncode:
            raise SongError("LilyPond-Fehler (siehe oben: Dateiname:Zeile:Spalte)")
        # only the expected files, and only as regular files (no links planted by the song)
        if not sandbox.take(work / f"{name}.pdf", OUT / f"{sid}.pdf"):
            raise SongError("LilyPond hat kein gültiges PDF erzeugt.")
        for ext in (".midi", ".mid"):
            if (work / f"{name}{ext}").exists() or (work / f"{name}{ext}").is_symlink():
                if not sandbox.take(work / f"{name}{ext}", OUT / f"{sid}{ext}", limit=5_000_000):
                    raise SongError("LilyPond hat keine gültige MIDI-Datei erzeugt.")
    finally:
        sandbox.clear(work)
    midi = next((OUT / f"{sid}{e}" for e in (".midi", ".mid") if (OUT / f"{sid}{e}").exists()), None)
    if not midi:
        raise SongError("Keine MIDI-Datei erzeugt. Fehlt `\\score { ... \\midi { } }`?")

    # 2) MIDI -> WAV
    wav = f"{base}.wav"
    run([fluidsynth_exe(), "-ni", "-q", "-g", "0.5", "-r", "48000", "-F", wav, rel(sf), rel(midi)],
        capture_output=True)
    if not (ROOT / wav).exists():
        raise SongError("FluidSynth hat keine WAV-Datei erzeugt.")

    # 3) Mastering: measure, raise gain, limiter; correct twice because the limiter costs loudness
    ffmpeg = ffmpeg_exe()
    gain = lufs - loudness(ffmpeg, wav, TRIM)
    for _ in range(2):
        gain += lufs - loudness(ffmpeg, wav, master_chain(gain))
    mp3 = OUT / f"{sid}.mp3"
    run([ffmpeg, "-y", "-loglevel", "error", "-i", wav, "-af", master_chain(gain),
         "-ar", "48000", "-b:a", "192k", rel(mp3)])

    (ROOT / wav).unlink()
    midi.unlink()
    info = run([ffmpeg, "-hide_banner", "-i", rel(mp3)], capture_output=True, text=True,
               encoding="utf-8", errors="replace", check=False).stderr
    h, m, sec = re.search(r"Duration: (\d+):(\d+):([\d.]+)", info).groups()
    length = int(h) * 3600 + int(m) * 60 + float(sec)
    print(f"  fertig: {rel(mp3)} und {rel(OUT / f'{sid}.pdf')}  (Länge {length:.1f} s inkl. Ausklang)")
    print(f"  Ordner: {mp3.parent}")
    return mp3


def main() -> None:
    setup_console()
    ap = argparse.ArgumentParser(description="LilyPond-Song -> Noten (PDF) + MP3", allow_abbrev=False)
    ap.add_argument("songs", nargs="*", help="Songs (Name, Datei oder Muster); leer = alle")
    ap.add_argument("--soundfont", type=Path, help="eigene .sf2-Datei")
    ap.add_argument("--lufs", type=float, default=-16.0, help="Ziel-Lautheit (Standard -16)")
    ap.add_argument("--open", action="store_true", help="MP3 danach abspielen")
    a = ap.parse_args()

    failed = []
    try:
        songs = resolve_songs(a.songs)
        sf = soundfont(a.soundfont)
        fluidsynth_exe()  # fail early (and download on Windows) before the first song
        print(f"SoundFont: {rel(sf)}")
    except (ToolError, SongError) as e:
        sys.exit(f"Fehler: {e}\n  Tipp: `uv run check` zeigt, was fehlt.")
    for song in songs:
        try:
            mp3 = render(song, sf, a.lufs)
            if a.open:
                open_file(mp3)
        except (SongError, ToolError, subprocess.CalledProcessError) as e:
            print(f"  Fehler: {e}")
            failed.append(song_id(song))
    if failed:
        sys.exit(f"\nNicht geklappt: {', '.join(failed)}")


if __name__ == "__main__":
    main()
