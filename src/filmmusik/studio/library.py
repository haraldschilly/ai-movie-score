"""What the studio knows about songs and the system, as plain dicts for JSON."""

from __future__ import annotations

from pathlib import Path

from .. import sandbox, tools
from ..tools import OUT, SONG_ID_RE, ToolError, ffmpeg_exe, film_of, fluidsynth_exe, lilypond_exe, rel, soundfont
from . import songs
from .engrave import read_json, song_dir

# A song is named by its ID everywhere in the studio: `band` or `nachtwald/01-vorspann`
# (tools.song_id). URLs carry it as `nachtwald~01-vorspann` (server.SongConvertor).
ID_RE = SONG_ID_RE


def song_path(name: str) -> Path | None:
    """`songs/<id>.ly` for a safe ID, else None (no path tricks, no linked film folders)."""
    return tools.song_file(name)


def all_songs() -> list[Path]:
    return tools.all_songs()


def films() -> list[dict]:
    """Every film folder with title and summary from its film.md, also films without songs."""
    return tools.films()


def create_film(title: object = "", about: object = "", moods: object = None) -> dict:
    """For „+ Neuer Film“: songs/<film>/ with a film.md; every field may be empty (tools.create_film)."""
    return tools.create_film(title, about, moods)


def merge_tracks(staves: list[dict], tracks: list[dict]) -> list[dict]:
    """Give each MIDI track the German name and colour group of its stave.

    LilyPond writes one MIDI track per stave in the same order, but leaves out
    staves without notes. Same count: pair them in order. Otherwise match by
    instrument, then fall back to the next unused stave."""
    if len(staves) == len(tracks):
        pairs = list(zip(staves, tracks))
    else:
        used: set[int] = set()
        pairs = []
        for t in tracks:
            idx = next((i for i, s in enumerate(staves) if i not in used and s["midi_instrument"] == t["instrument"]), None)
            if idx is None:
                idx = next((i for i in range(len(staves)) if i not in used), None)
            if idx is not None:
                used.add(idx)
            pairs.append((staves[idx] if idx is not None else None, t))
    out = []
    for s, t in pairs:
        out.append({
            "name": s["name"] if s else (t["instrument"] or f"Spur {t['index']}"),
            "group": s["group"] if s else songs.group_of(t["instrument"], t["drums"]),
            "instrument": t["instrument"] or (s["midi_instrument"] if s else None),
            "channel": t["channel"],
            "program": t["program"],
            "drums": t["drums"],
            "track": t["index"],
            "count": len(t["notes"]),
        })
    return out


def notes(name: str) -> dict | None:
    """MIDI notes plus German track names, for pianoroll, mixer and ticker."""
    p = song_path(name)
    data = read_json(song_dir(name) / "notes.json")
    if not p or not data:
        return None
    meta = songs.parse(p)
    merged = merge_tracks(meta["staves"], data["tracks"])
    for m, t in zip(merged, data["tracks"]):
        t.update({k: m[k] for k in ("name", "group")})
    return data


def summary(name: str) -> dict | None:
    p = song_path(name)
    if not p:
        return None
    meta = songs.parse(p)
    film = film_of(name)
    mtime = p.stat().st_mtime
    d = song_dir(name)
    eng = read_json(d / "engrave.json") or {}
    data = read_json(d / "notes.json")
    tracks = merge_tracks(meta["staves"], data["tracks"]) if data else [
        {**s, "instrument": s["midi_instrument"], "channel": None, "program": None, "track": None, "count": 0}
        for s in meta["staves"]
    ]
    score = d / "score.svg"
    mp3 = OUT / f"{name}.mp3"
    mp3_mtime = mp3.stat().st_mtime if mp3.exists() else None
    return {
        **{k: v for k, v in meta.items() if k != "staves"},
        "name": name,
        "stem": p.stem,
        "film": film,
        "file": rel(p).replace("\\", "/"),
        "mtime": mtime,
        "duration": data["duration"] if data else None,
        "bars": len(data["bars"]) if data else None,
        "tracks": tracks,
        "engrave": {
            "ok": eng.get("ok"),
            "fresh": eng.get("source_mtime") == mtime,
            "errors": eng.get("errors", []),
            "warnings": eng.get("warnings", []),
            "seconds": eng.get("seconds"),
            "score_version": score.stat().st_mtime if score.exists() else None,
        },
        "master": {
            "exists": mp3_mtime is not None,
            "mtime": mp3_mtime,
            "stale": mp3_mtime is not None and mp3_mtime < mtime,
            "file": rel(mp3).replace("\\", "/"),
            "folder": str(mp3.parent),
        },
    }


def song_list() -> list[dict]:
    return [s for s in (summary(tools.song_id(p)) for p in all_songs()) if s]


def system_status(auto: bool = False) -> dict:
    """Same checks as `uv run check`; with auto=True it may download the SoundFont."""
    checks = {
        "lilypond": ("LilyPond", lambda: lilypond_exe()),
        "ffmpeg": ("ffmpeg", lambda: ffmpeg_exe()),
        "fluidsynth": ("FluidSynth", lambda: fluidsynth_exe(auto=auto)),
        "soundfont": ("SoundFont", lambda: rel(soundfont(auto=auto))),
    }
    out = {}
    for key, (label, fn) in checks.items():
        try:
            out[key] = {"label": label, "ok": True, "detail": str(fn())}
        except ToolError as e:
            out[key] = {"label": label, "ok": False, "detail": str(e)}
    active, text = sandbox.status()  # optional: no LED, shown under Technik > System
    out["sandbox"] = {"label": "Sandbox", "ok": active, "detail": text, "optional": True}
    return out
