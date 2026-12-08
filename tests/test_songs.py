"""Sanity checks for every song in songs/: the rules from AGENTS.md, and that it compiles.

The compile test runs LilyPond (about 1–3 s per song) into a temp folder and fails on
any warning, e.g. a bar check: AGENTS.md wants every voice to have the same length.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest

from filmmusik import render as render_mod
from filmmusik.render import SongError
from filmmusik.studio import engrave as engrave_mod
from filmmusik.tools import FILM_NOTES, FILM_NOTES_MAX, ROOT, SONGS, all_songs, film_dirs, lilypond_exe, song_id

SONG_FILES = all_songs()  # loose songs and the songs in film folders (songs/<film>/*.ly)
ids = song_id


def test_there_are_songs() -> None:
    assert len(SONG_FILES) >= 5


def test_film_folders() -> None:
    """A film is a folder songs/<film>/ with songs and an optional film.md (see AGENTS.md)."""
    loose = {p.stem for p in SONGS.glob("*.ly")}
    for d in sorted(p for p in SONGS.iterdir() if p.is_dir()):
        assert d in film_dirs(), f"{d.name}: Filmordner klein, ohne Umlaute/Leerzeichen, kein Link"
        assert d.name not in loose, f"Film {d.name} heißt wie ein Song: render {d.name} wäre mehrdeutig"
        assert not [p for p in d.iterdir() if p.is_dir()], f"{d.name}: keine Unterordner im Film"
        notes = d / FILM_NOTES
        if notes.exists():
            assert notes.stat().st_size <= FILM_NOTES_MAX, f"{d.name}/film.md ist zu groß"
            notes.read_text(encoding="utf-8")  # UTF-8


@pytest.mark.parametrize("song", SONG_FILES, ids=ids)
def test_follows_agents_rules(song: Path) -> None:
    src = song.read_text(encoding="utf-8")
    assert re.fullmatch(r"[a-z0-9][a-z0-9-]*", song.stem), "Dateiname: klein, ohne Umlaute/Leerzeichen"
    assert '\\version "2.24.0"' in src
    assert re.search(r"\\header\s*\{[^}]*\btitle\s*=", src), "\\header mit title fehlt"
    assert "tagline = ##f" in src
    assert re.search(r"\\layout\s*\{", src), "Score für das Notenblatt fehlt"
    assert re.search(r"\\midi\s*\{", src), "Score für den Klang fehlt"
    assert "\\autoChange" not in src, "\\autoChange verliert Tonartwechsel"


@pytest.mark.parametrize("song", SONG_FILES, ids=ids)
def test_compiles_without_warnings(song: Path, tmp_path: Path) -> None:
    r = subprocess.run(
        [lilypond_exe(), *render_mod.LILYPOND_PDF, "--loglevel=WARN", "-o", str(tmp_path / song.stem),
         song.relative_to(ROOT).as_posix()],
        cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    assert r.returncode == 0, r.stderr
    problems = [line for line in r.stderr.splitlines() if re.search(r"(warning|error):", line)]
    assert not problems, "\n".join(problems)
    assert (tmp_path / f"{song.stem}.pdf").exists()
    assert any((tmp_path / f"{song.stem}{e}").exists() for e in (".midi", ".mid"))


# --- the safety check sits in front of LilyPond in both pipelines ---------------------

EVIL = '\\version "2.24.0"\n#(system "touch pwned")\n{ c\'1 }\n'


def _no_lilypond(*args, **kw):
    raise AssertionError("LilyPond darf für eine unsichere Datei nicht starten")


def test_render_refuses_unsafe_song(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    song = tmp_path / "evil.ly"
    song.write_text(EVIL, encoding="utf-8")
    monkeypatch.setattr(render_mod, "run", _no_lilypond)
    monkeypatch.setattr(render_mod, "OUT", tmp_path / "out")
    with pytest.raises(SongError, match="Zeile 2"):
        render_mod.render(song, Path("unused.sf2"), -16.0)


def test_engrave_refuses_unsafe_song(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    song = tmp_path / "evil.ly"
    song.write_text(EVIL, encoding="utf-8")
    monkeypatch.setattr(engrave_mod, "run", _no_lilypond)
    monkeypatch.setattr(engrave_mod, "STUDIO", tmp_path / "studio")
    result = engrave_mod.engrave(song)
    assert result["ok"] is False
    assert result["errors"][0]["line"] == 2
    assert (tmp_path / "studio" / "evil" / "engrave.json").exists()


def test_render_rejects_abbreviated_options() -> None:
    import sys
    r = subprocess.run([sys.executable, "-m", "filmmusik.render", "band", "--so", "/x.sf2"],
                       cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 2
    assert "unrecognized arguments" in r.stderr
