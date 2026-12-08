"""Check (and where possible set up) everything the pipeline needs.

    uv run check          # prüft, lädt fehlende Teile (SoundFont, FluidSynth auf Windows)
    uv run check --no-download

Output is meant for the agent: one line per part (OK / FEHLT + what to do),
then a list of existing songs. Exit code 0 = ready to render.
"""

from __future__ import annotations

import argparse
import json
import platform
import sys
import urllib.request

from . import sandbox
from .tools import (
    OUT,
    SONGS,
    ToolError,
    all_songs,
    ffmpeg_exe,
    film_songs,
    films,
    fluidsynth_exe,
    lilypond_exe,
    rel,
    setup_console,
    song_id,
    soundfont,
)


def running_studio() -> str | None:
    """URL of the running Klangbrücke studio, or None (server.json + a quick request, no PID tricks)."""
    try:
        info = json.loads((OUT / ".studio" / "server.json").read_text(encoding="utf-8"))
        with urllib.request.urlopen(info["url"] + "api/state", timeout=0.7) as r:
            if r.status == 200:
                return info["url"]
    except Exception:  # noqa: BLE001 - not running, stale file or no network stack
        pass
    return None


def studio_line() -> str:
    url = running_studio()
    if url:
        return (f"Studio: läuft auf {url} – dort sieht und hört man alles live, "
                "also `uv run render <name>` ohne --open")
    return "Studio: aus (starten mit `uv run studio` oder Doppelklick auf „Studio starten“)"


def main() -> None:
    setup_console()
    ap = argparse.ArgumentParser(description="Prüft die Einrichtung")
    ap.add_argument("--no-download", action="store_true", help="nichts herunterladen")
    a = ap.parse_args()
    auto = not a.no_download

    print(f"System: {platform.system()} {platform.machine()}, Python {platform.python_version()}")
    checks = [
        ("LilyPond (Noten)", lambda: lilypond_exe()),
        ("ffmpeg (MP3)", lambda: ffmpeg_exe()),
        ("FluidSynth (Klang)", lambda: fluidsynth_exe(auto=auto)),
        ("SoundFont (Instrumente)", lambda: rel(soundfont(auto=auto))),
    ]
    ok = True
    for name, fn in checks:
        try:
            print(f"[OK]    {name}: {fn()}")
        except ToolError as e:
            ok = False
            print(f"[FEHLT] {name}: {e}")

    # not required: without it LilyPond runs with the song check only (and that is the case
    # on Windows and macOS anyway)
    active, text = sandbox.status()
    print(f"[{'OK' if active else 'HINWEIS'}]{' ' * (4 if active else 1)}Sandbox (Linux): {text}")

    ids = [song_id(s) for s in all_songs()]
    loose = [i for i in ids if "/" not in i]
    print(f"\nEinzelstücke in {rel(SONGS)}/: " + (", ".join(loose) or "noch keine"))
    film_list = films()
    for f in film_list:
        title = f" „{f['title']}“" if f["title"] != f["name"] else ""
        notes = ", mit film.md" if f["notes"] else ""
        stems = ", ".join(s.stem for s in film_songs(f["name"])) or "noch keine Stücke"
        print(f"Film {f['name']}{title} ({rel(SONGS / f['name'])}/{notes}): {stems}")
    if not film_list:
        print("Filme: noch keine (ein Film ist ein Ordner songs/<film>/)")
    done = [i for i in ids if (OUT / f"{i}.mp3").exists()]
    print(f"Fertige MP3s in {rel(OUT)}/: " + (", ".join(done) or "noch keine"))
    print(studio_line())
    print("\nBEREIT: `uv run render <name>` (Song im Film: `<film>/<name>`, ganzer Film: `<film>`)" if ok else "\nNOCH NICHT BEREIT: siehe [FEHLT] oben.")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
