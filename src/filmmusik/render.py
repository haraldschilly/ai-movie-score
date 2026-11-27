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
import glob
import re
import subprocess
import sys
from pathlib import Path

from .lysafe import UnsafeLy, check_file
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


def render(song: Path, sf: Path, lufs: float) -> Path:
    OUT.mkdir(exist_ok=True)
    name = song.stem
    base = f"output/{name}"
    print(f"\n♪ {rel(song)}", flush=True)

    # 0) Sicherheit: kein Scheme-Code, kein \include (LilyPond hat kein -dsafe mehr)
    try:
        check_file(song)
    except UnsafeLy as e:
        raise SongError(f"{rel(song)}: {e}") from None

    # 1) Noten (PDF) + MIDI
    r = run([lilypond_exe(), "--loglevel=WARN", "-o", base, song], check=False,
            capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.stderr.strip():
        print(r.stderr.strip())
    if r.returncode:
        raise SongError("LilyPond-Fehler (siehe oben: Dateiname:Zeile:Spalte)")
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
