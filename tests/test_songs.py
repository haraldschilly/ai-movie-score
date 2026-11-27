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
from filmmusik.tools import ROOT, SONGS, lilypond_exe

SONG_FILES = sorted(SONGS.glob("*.ly"))
ids = lambda p: p.stem  # noqa: E731


def test_there_are_songs() -> None:
    assert len(SONG_FILES) >= 5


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
         str(song.relative_to(ROOT))],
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
