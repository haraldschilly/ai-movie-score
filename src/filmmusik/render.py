"""Render LilyPond songs to sheet music (PDF) and a mastered MP3.

    uv run render                      # alle Songs in songs/
    uv run render verfolgung           # songs/verfolgung.ly (Endung und Ordner optional)
    uv run render songs/*.ly --open    # danach MP3 abspielen
    Optionen: --soundfont PATH, --lufs -16, --open

Pipeline per song:
    lilypond  ->  output/<name>.pdf + MIDI
    fluidsynth (SoundFont)  ->  WAV, 48 kHz
    ffmpeg: trim trailing silence, measure loudness (EBU R128),
            raise gain to target LUFS, limiter at about -2 dBFS  ->  output/<name>.mp3
"""

from __future__ import annotations

import argparse
import contextlib
import glob
import os
import re
import shutil
import subprocess
import sys
import time
from collections.abc import Iterator
from pathlib import Path

from . import sandbox
from .lysafe import UnsafeLy, check_source
from .tools import (
    OUT,
    ROOT,
    SONGS,
    ToolError,
    ffmpeg_exe,
    fluidsynth_exe,
    lilypond_exe,
    open_file,
    rel,
    setup_console,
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


def resolve_songs(args: list[str]) -> list[Path]:
    """Accept `songs/x.ly`, `x.ly`, `x` and globs (PowerShell/cmd don't expand `*`)."""
    if not args:
        found = sorted(SONGS.glob("*.ly"))
        if not found:
            raise SongError(f"Keine Songs in {rel(SONGS)}/")
        return found
    out: list[Path] = []
    for a in args:
        if any(c in a for c in "*?["):
            hits = sorted(Path(p) for p in glob.glob(a)) or sorted(SONGS.glob(Path(a).name))
            hits = [h for h in hits if h.is_file() and h.suffix == ".ly"]  # `*` must not render README.md
            if not hits:
                raise SongError(f"Nichts gefunden für {a}")
            out += hits
            continue
        cands = [Path(a), ROOT / a, SONGS / a, SONGS / f"{a}.ly"]
        p = next((c for c in cands if c.is_file()), None)
        if not p:
            names = ", ".join(s.stem for s in sorted(SONGS.glob("*.ly")))
            raise SongError(f"Song nicht gefunden: {a}\n  Vorhanden: {names}")
        out.append(p)
    return [p.resolve() for p in out]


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
    together; both would write and delete output/<name>.wav and .midi. The second waits.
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
                raise SongError(f"{name} wird schon gerendert (oder {rel(lock)} ist übrig geblieben).") from None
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
    with song_lock(song.stem):
        return _render(song, sf, lufs)


def _render(song: Path, sf: Path, lufs: float) -> Path:
    name = song.stem
    base = f"output/{name}"

    # 0) Sicherheit: kein Scheme-Code, kein \include (LilyPond hat kein -dsafe mehr). LilyPond
    #    bekommt genau die geprüften Bytes als Kopie, nicht die Datei, die sich inzwischen
    #    geändert haben könnte; unter Linux läuft es dazu in der Sandbox (sandbox.py).
    work = OUT / f".work-{name}"
    shutil.rmtree(work, ignore_errors=True)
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
        if not sandbox.take(work / f"{name}.pdf", OUT / f"{name}.pdf"):
            raise SongError("LilyPond hat kein gültiges PDF erzeugt.")
        for ext in (".midi", ".mid"):
            if (work / f"{name}{ext}").exists() or (work / f"{name}{ext}").is_symlink():
                if not sandbox.take(work / f"{name}{ext}", OUT / f"{name}{ext}", limit=5_000_000):
                    raise SongError("LilyPond hat keine gültige MIDI-Datei erzeugt.")
    finally:
        shutil.rmtree(work, ignore_errors=True)
    midi = next((OUT / f"{name}{e}" for e in (".midi", ".mid") if (OUT / f"{name}{e}").exists()), None)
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
    mp3 = OUT / f"{name}.mp3"
    run([ffmpeg, "-y", "-loglevel", "error", "-i", wav, "-af", master_chain(gain),
         "-ar", "48000", "-b:a", "192k", rel(mp3)])

    (ROOT / wav).unlink()
    midi.unlink()
    info = run([ffmpeg, "-hide_banner", "-i", rel(mp3)], capture_output=True, text=True,
               encoding="utf-8", errors="replace", check=False).stderr
    h, m, sec = re.search(r"Duration: (\d+):(\d+):([\d.]+)", info).groups()
    length = int(h) * 3600 + int(m) * 60 + float(sec)
    print(f"  fertig: {rel(mp3)} und {rel(OUT / f'{name}.pdf')}  (Länge {length:.1f} s inkl. Ausklang)")
    print(f"  Ordner: {OUT}")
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
            failed.append(song.name)
    if failed:
        sys.exit(f"\nNicht geklappt: {', '.join(failed)}")


if __name__ == "__main__":
    main()
