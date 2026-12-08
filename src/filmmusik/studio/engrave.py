"""Live preview: engrave a song to an SVG score + MIDI in `output/.studio/<name>/`.

Much faster than the full render (no audio): about 1–3 s per song. The score is
cropped to one long SVG (`-dcrop`), and every note in it links back to its line
in the `.ly` file (`textedit://file:line:char:column`), which the studio uses for
"click a note, jump to the code".

If LilyPond fails, the last good score stays in place and `engrave.json` lists
the errors, so the studio can show "line 12 has a mistake" next to the old score.
"""

from __future__ import annotations

import json
import os
import re
import tempfile
import threading
import time
from pathlib import Path

from .. import lysafe, sandbox
from ..render import run
from ..tools import OUT, key, lilypond_exe, rel, song_id
from . import midi

STUDIO = OUT / ".studio"
# note times for the playhead in the score (trusted studio code, see the file)
SETTINGS = Path(__file__).parent / "lilypond" / "studio-settings.ly"
# bump when the preview output changes, so old previews are engraved again
PREVIEW_VERSION = 2

# with LC_ALL=C LilyPond writes English keywords, whatever the system language is
RE_DIAG = re.compile(
    r"^(?P<file>[^\n]+?\.(?:ly|ily)):(?P<line>\d+):(?P<col>\d+): "
    r"(?P<kind>error|warning|fatal error|programming error): (?P<msg>.*)$",
    re.M,
)
NOISE = ("ignoring unsupported formats",)


def song_dir(name: str) -> Path:
    """output/.studio/<key>/ for a song ID: flat, so `nachtwald/01-vorspann` and
    `piraten/01-vorspann` never share a folder (and nothing nests inside a song's folder)."""
    return STUDIO / key(name)


def read_json(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def write_json(path: Path, data: dict) -> None:
    tmp = path.with_name(f"{path.name}.{os.getpid()}-{threading.get_ident()}.part")  # parallel runs: own file
    tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)


def diagnostics(log: str) -> tuple[list[dict], list[dict]]:
    errors, warnings = [], []
    for m in RE_DIAG.finditer(log):
        item = {
            "file": Path(m["file"]).name,
            "line": int(m["line"]),
            "col": int(m["col"]),
            "message": m["msg"].strip(),
        }
        (warnings if m["kind"] == "warning" else errors).append(item)
    return errors, warnings


def needs_engrave(song: Path) -> bool:
    info = read_json(song_dir(song_id(song)) / "engrave.json")
    try:
        return (not info or info.get("source_mtime") != song.stat().st_mtime
                or info.get("version") != PREVIEW_VERSION)
    except OSError:
        return False


def engrave(song: Path) -> dict:
    """Blocking; call it from a worker thread."""
    name = song_id(song)
    dest = song_dir(name)
    source_mtime = song.stat().st_mtime
    t0 = time.monotonic()
    source = song.read_text(encoding="utf-8", errors="replace")
    try:
        lysafe.check_source(source)
    except lysafe.UnsafeLy as e:
        # never hand this file to LilyPond; keep the last good score
        dest.mkdir(parents=True, exist_ok=True)
        result = {
            "name": name, "ok": False, "version": PREVIEW_VERSION,
            "errors": [{"file": song.name, "line": e.line, "col": e.col, "message": e.what}],
            "warnings": [], "log": str(e), "seconds": 0.0, "source_mtime": source_mtime,
            "engraved_at": time.time(), "has_score": (dest / "score.svg").exists(),
        }
        write_json(dest / "engrave.json", result)
        return result
    # a fresh folder per run: two runs of the same song (e.g. two studios open) must not
    # clear each other's files, which looked like "LilyPond-Fehler in Zeile 0"
    STUDIO.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix=f".tmp-{key(name)}-", dir=STUDIO))
    try:
        return _engrave_in(song, source, name, dest, tmp, source_mtime, t0)
    finally:
        sandbox.clear(tmp)


def _engrave_in(song: Path, source: str, name: str, dest: Path, tmp: Path,
                source_mtime: float, t0: float) -> dict:
    env = {**os.environ, "LC_ALL": "C", "LANG": "C", "LANGUAGE": "C"}
    # LilyPond gets exactly the checked bytes (a copy in the job folder, not the song file that
    # may have changed since) and runs in the sandbox where there is one (Linux, sandbox.py)
    copy = tmp / song.name
    copy.write_text(source, encoding="utf-8")
    stem = song.stem  # file names inside the job folder
    r = run(
        sandbox.wrap([lilypond_exe(), "--svg", "-dcrop", "-dno-print-pages", "--loglevel=WARN",
                      f"-dinclude-settings={Path(rel(SETTINGS)).as_posix()}", "-o", rel(tmp / stem), rel(copy)],
                     writable=tmp, readable=[SETTINGS]),
        check=False, capture_output=True, text=True, encoding="utf-8", errors="replace", env=env,
    )
    log = "\n".join(line for line in (r.stderr or "").splitlines() if not any(n in line for n in NOISE))
    log = log.replace(rel(copy), rel(song)).replace(copy.as_posix(), rel(song))
    errors, warnings = diagnostics(log)
    svg = tmp / f"{stem}.cropped.svg"
    mid = next((tmp / f"{stem}{e}" for e in (".midi", ".mid")
                if (tmp / f"{stem}{e}").exists() or (tmp / f"{stem}{e}").is_symlink()), None)
    dest.mkdir(parents=True, exist_ok=True)
    # only regular files come out of the job folder (no links or FIFOs the song may have left)
    ok = r.returncode == 0 and sandbox.take(svg, dest / "score.svg")
    if not ok and not errors:
        last = log.strip().splitlines()[-1] if log.strip() else "LilyPond-Fehler"
        errors.append({"file": song.name, "line": 0, "col": 0,
                       "message": last if r.returncode else "Keine gültige Partitur erzeugt."})

    if ok:
        if mid and sandbox.take(mid, dest / "score.midi", limit=5_000_000):
            try:
                write_json(dest / "notes.json", midi.read(dest / "score.midi"))
            except (ValueError, IndexError) as e:
                warnings.append({"file": song.name, "line": 0, "col": 0, "message": f"MIDI unlesbar: {e}"})
        else:
            for f in ("score.midi", "notes.json"):
                (dest / f).unlink(missing_ok=True)
            warnings.append({"file": song.name, "line": 0, "col": 0,
                             "message": "Keine MIDI-Datei erzeugt. Fehlt `\\score { … \\midi { } }`?"})

    result = {
        "name": name,
        "version": PREVIEW_VERSION,
        "ok": ok,
        "errors": errors,
        "warnings": warnings,
        "log": log,
        "seconds": round(time.monotonic() - t0, 2),
        "source_mtime": source_mtime,
        "engraved_at": time.time(),
        "has_score": (dest / "score.svg").exists(),
    }
    write_json(dest / "engrave.json", result)
    return result
