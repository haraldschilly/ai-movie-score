"""Render LilyPond songs to sheet music (PDF), MIDI and a mastered MP3.

    uv run render songs/abenteuer.ly [songs/band.ly ...] [--soundfont PATH] [--lufs -16]

Pipeline per song:
    lilypond  ->  output/<name>.pdf + output/<name>.midi
    fluidsynth (SoundFont)  ->  WAV, 48 kHz
    ffmpeg: trim trailing silence, measure loudness (EBU R128),
            raise gain to target LUFS, limiter at about -2 dBFS  ->  output/<name>.mp3
"""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path.cwd()
OUT = ROOT / "output"
SF_DIR = ROOT / "soundfonts"

# Free General-MIDI SoundFont (GeneralUser GS License v2.0, redistributable)
SF_NAME = "GeneralUser-GS.sf2"
SF_URL = "https://github.com/mrbumpy409/GeneralUser-GS/raw/main/GeneralUser-GS.sf2"
SYSTEM_SF = [
    Path("/usr/share/sounds/sf2/FluidR3_GM.sf2"),
    Path("/usr/share/soundfonts/FluidR3_GM.sf2"),
    Path("/opt/homebrew/share/soundfonts/default.sf2"),
]

LIMIT = 0.79  # limiter ceiling, linear (= about -2 dBFS)


def die(msg: str) -> None:
    sys.exit(f"Fehler: {msg}")


def run(cmd: list, check: bool = True, **kw) -> subprocess.CompletedProcess:
    return subprocess.run([str(c) for c in cmd], check=check, **kw)


# --- tools --------------------------------------------------------------


def lilypond_exe() -> str:
    import lilypond

    return str(lilypond.executable())


def ffmpeg_exe() -> str:
    import imageio_ffmpeg

    return imageio_ffmpeg.get_ffmpeg_exe()


def fluidsynth_exe() -> str:
    exe = shutil.which("fluidsynth")
    if not exe:
        die(
            "FluidSynth ist nicht installiert.\n"
            "  macOS:   brew install fluid-synth\n"
            "  Windows: siehe README (FluidSynth-Release von GitHub, bin-Ordner in den PATH)\n"
            "  Linux:   sudo apt install fluidsynth"
        )
    return exe


def soundfont(explicit: Path | None) -> Path:
    if explicit:
        if not explicit.exists():
            die(f"SoundFont nicht gefunden: {explicit}")
        return explicit
    preferred = SF_DIR / SF_NAME
    if preferred.exists():
        return preferred
    local = sorted(SF_DIR.glob("*.sf[23]"))
    if local:
        return local[0]
    SF_DIR.mkdir(exist_ok=True)
    print(f"Lade SoundFont {SF_NAME} herunter (einmalig, ca. 30 MB) ...")
    try:
        tmp = preferred.with_suffix(".part")
        urllib.request.urlretrieve(SF_URL, tmp)
        with tmp.open("rb") as f:
            if f.read(4) != b"RIFF":
                raise ValueError("keine SoundFont-Datei")
        tmp.rename(preferred)
        return preferred
    except Exception as e:  # noqa: BLE001
        print(f"  Download fehlgeschlagen ({e}).")
    for p in SYSTEM_SF:
        if p.exists():
            print(f"  Verwende stattdessen {p}")
            return p
    die(f"Kein SoundFont. Lege eine .sf2-Datei in den Ordner {SF_DIR}")
    raise AssertionError


# --- pipeline -----------------------------------------------------------

TRIM = "highpass=f=30,areverse,silenceremove=start_periods=1:start_threshold=-60dB,areverse"


def master_chain(gain_db: float) -> str:
    return f"{TRIM},volume={gain_db:.2f}dB,alimiter=limit={LIMIT}:level=disabled:attack=3:release=60"


def loudness(ffmpeg: str, wav: Path, chain: str) -> float:
    r = run(
        [ffmpeg, "-hide_banner", "-nostats", "-i", wav, "-af", f"{chain},ebur128", "-f", "null", "-"],
        capture_output=True,
        text=True,
    )
    summary = r.stderr[r.stderr.rindex("Summary:") :]
    return float(re.search(r"I:\s+(-?[\d.]+) LUFS", summary).group(1))


def render(song: Path, sf: Path, lufs: float) -> None:
    if not song.exists():
        die(f"Datei nicht gefunden: {song}")
    OUT.mkdir(exist_ok=True)
    base = OUT / song.stem
    print(f"\n♪ {song}")

    # 1) Noten (PDF) + MIDI
    run([lilypond_exe(), "--loglevel=WARN", "-o", base, song])
    midi = next((p for p in (base.with_suffix(".midi"), base.with_suffix(".mid")) if p.exists()), None)
    if not midi:
        die("LilyPond hat keine MIDI-Datei erzeugt. Fehlt ein \\score { ... \\midi { } } ?")

    # 2) MIDI -> WAV
    wav = base.with_suffix(".wav")
    run([fluidsynth_exe(), "-ni", "-q", "-g", "0.5", "-r", "48000", "-F", wav, sf, midi])

    # 3) Mastering: measure, raise gain, limiter; correct twice because the limiter costs loudness
    ffmpeg = ffmpeg_exe()
    gain = lufs - loudness(ffmpeg, wav, TRIM)
    for _ in range(2):
        gain += lufs - loudness(ffmpeg, wav, master_chain(gain))
    mp3 = base.with_suffix(".mp3")
    run([ffmpeg, "-y", "-loglevel", "error", "-i", wav, "-af", master_chain(gain),
         "-ar", "48000", "-b:a", "192k", mp3])

    wav.unlink()
    midi.unlink()
    info = run([ffmpeg, "-hide_banner", "-i", mp3], capture_output=True, text=True, check=False).stderr
    h, m, sec = re.search(r"Duration: (\d+):(\d+):([\d.]+)", info).groups()
    length = int(h) * 3600 + int(m) * 60 + float(sec)
    print(f"  fertig: {mp3.relative_to(ROOT)} und {base.with_suffix('.pdf').relative_to(ROOT)}"
          f"  (Länge {length:.1f} s inkl. Ausklang)")


def main() -> None:
    ap = argparse.ArgumentParser(description="LilyPond-Song -> PDF + MP3")
    ap.add_argument("songs", nargs="+", type=Path, help="eine oder mehrere .ly-Dateien")
    ap.add_argument("--soundfont", type=Path, help="eigene .sf2-Datei")
    ap.add_argument("--lufs", type=float, default=-16.0, help="Ziel-Lautheit (Standard -16)")
    a = ap.parse_args()

    sf = soundfont(a.soundfont)
    print(f"SoundFont: {sf}")
    for song in a.songs:
        try:
            render(song, sf, a.lufs)
        except subprocess.CalledProcessError as e:
            die(f"{song}: Befehl fehlgeschlagen ({e.cmd[0]}). Fehlermeldung oben lesen.")


if __name__ == "__main__":
    main()
