"""Films: songs/<film>/<song>.ly, optional film.md, output mirrored to output/<film>/.

Everything runs on a small fake songs/ folder in tmp_path; LilyPond is not needed.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from filmmusik import render as render_mod
from filmmusik import tools
from filmmusik.render import SongError, resolve_songs, song_lock

SONG = '\\version "2.24.0"\n\\header { title = "T" tagline = ##f }\n{ c\'1 }\n'


@pytest.fixture
def songs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "repo"
    s = root / "songs"
    for rel in ("band.ly", "messer.ly", "nachtwald/01-vorspann.ly", "nachtwald/02-jagd.ly",
                "piraten/01-vorspann.ly", "piraten/messer.ly"):
        (s / rel).parent.mkdir(parents=True, exist_ok=True)
        (s / rel).write_text(SONG, encoding="utf-8")
    (s / "nachtwald" / "film.md").write_text(
        "# Die Nacht im Wald\n\n## Worum geht es?\n\nZwei Freunde verlaufen sich.\nEs wird dunkel.\n\n"
        "## Klang für alle Stücke\n\n- Besetzung: Flöte, Streicher\n", encoding="utf-8")
    (s / "leer").mkdir()  # a film without songs yet
    (s / "Nicht Gueltig").mkdir()  # not a film name: ignored
    (s / "Nicht Gueltig" / "x.ly").write_text(SONG, encoding="utf-8")
    (s / "nachtwald" / "tief").mkdir()  # two levels: ignored
    (s / "nachtwald" / "tief" / "y.ly").write_text(SONG, encoding="utf-8")
    for mod in (tools, render_mod):
        monkeypatch.setattr(mod, "SONGS", s)
        monkeypatch.setattr(mod, "ROOT", root)
    monkeypatch.setattr(render_mod, "OUT", root / "output")
    monkeypatch.chdir(root)
    return s


def ids(paths: list[Path]) -> list[str]:
    return [tools.song_id(p) for p in paths]


# --- tools -----------------------------------------------------------------------------


def test_all_songs_loose_first_then_films(songs: Path) -> None:
    assert ids(tools.all_songs()) == ["band", "messer", "nachtwald/01-vorspann", "nachtwald/02-jagd",
                                      "piraten/01-vorspann", "piraten/messer"]


def test_song_id_and_key(songs: Path) -> None:
    assert tools.song_id(songs / "nachtwald" / "01-vorspann.ly") == "nachtwald/01-vorspann"
    assert tools.song_id(songs / "band.ly") == "band"
    assert tools.song_id(Path("/elsewhere/frei.ly")) == "frei"  # outside songs/: plain stem as before
    assert tools.song_id(songs / "nachtwald" / "tief" / "y.ly") == "y"
    assert tools.key("nachtwald/01-vorspann") == "nachtwald~01-vorspann"
    assert tools.from_key("nachtwald~01-vorspann") == "nachtwald/01-vorspann"


@pytest.mark.parametrize("sid", ["band", "nachtwald/01-vorspann", "piraten/messer"])
def test_song_file_valid(songs: Path, sid: str) -> None:
    assert tools.song_file(sid) == songs / f"{sid}.ly"


@pytest.mark.parametrize("sid", [
    "gibtsnicht", "nachtwald/gibtsnicht", "../band", "nachtwald/../band", "/band", "nachtwald/tief/y",
    "Nicht Gueltig/x", "nachtwald\\01-vorspann", "band\n", "nachtwald/", "", "Nachtwald/01-vorspann",
])
def test_song_file_refuses(songs: Path, sid: str) -> None:
    assert tools.song_file(sid) is None


def test_song_file_refuses_symlinked_film(songs: Path, tmp_path: Path) -> None:
    outside = tmp_path / "draussen"
    outside.mkdir()
    (outside / "x.ly").write_text(SONG, encoding="utf-8")
    try:
        (songs / "link").symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip("keine Symlinks auf diesem System")
    assert tools.song_file("link/x") is None
    assert "link" not in [d.name for d in tools.film_dirs()]
    assert "link/x" not in ids(tools.all_songs())


def test_films_with_title_and_summary(songs: Path) -> None:
    films = {f["name"]: f for f in tools.films()}
    assert sorted(films) == ["leer", "nachtwald", "piraten"]
    assert films["nachtwald"] == {"name": "nachtwald", "title": "Die Nacht im Wald", "notes": True,
                                  "summary": "Zwei Freunde verlaufen sich. Es wird dunkel."}
    assert films["piraten"] == {"name": "piraten", "title": "piraten", "notes": False, "summary": ""}


def test_film_notes_are_capped(songs: Path) -> None:
    (songs / "piraten" / "film.md").write_text("# P\n\n" + "x" * 50_000, encoding="utf-8")
    assert len(tools.read_film_notes("piraten")) == tools.FILM_NOTES_MAX
    assert tools.film_info("piraten")["summary"].endswith("…")


# --- a new film ("+ Neuer Film" in the studio) -----------------------------------------


@pytest.mark.parametrize(("title", "slug"), [
    ("Die Nacht im Wald", "die-nacht-im-wald"),
    ("Ärger über Größe", "aerger-ueber-groesse"),
    ("  Café – Crème! ", "cafe-creme"),
    ("!!!", "film"),
    ("", "film"),
])
def test_film_slug(title: str, slug: str) -> None:
    assert tools.film_slug(title) == slug


def test_film_slug_of_a_long_title_fits() -> None:
    slug = tools.film_slug("Der allerlängste Filmtitel, den sich ein Kind je ausgedacht hat, wirklich")
    assert len(slug) <= tools.FILM_SLUG_MAX and not slug.endswith("-")
    assert tools.FILM_RE.match(slug + "-999")


def test_new_film_name_skips_what_is_taken(songs: Path) -> None:
    assert tools.new_film_name("Die Nacht im Wald") == "die-nacht-im-wald"
    assert tools.new_film_name("Nachtwald") == "nachtwald-2"  # folder exists
    assert tools.new_film_name("Band") == "band-2"  # a loose song songs/band.ly: render band would be ambiguous
    assert tools.new_film_name("") == "film-1"
    (songs / "film-1").mkdir()
    assert tools.new_film_name("") == "film-2"


def test_film_notes_text_with_everything() -> None:
    text = tools.film_notes_text("Die Nacht im Wald", "Zwei Freunde verlaufen sich.", ["gruselig", "spannend"])
    assert text == ("# Die Nacht im Wald\n\n## Worum geht es?\nZwei Freunde verlaufen sich.\n\n"
                    "## Klang für alle Stücke\n- Grundstimmung: gruselig, spannend\n"
                    "- Besetzung: noch offen\n- Tonart und Tempo: noch offen\n")


def test_create_film_with_everything(songs: Path) -> None:
    info = tools.create_film("Im All", "Ein Roboter sucht seinen Hund.", ["abenteuerlich", "fröhlich"])
    assert info == {"name": "im-all", "title": "Im All", "notes": True,
                    "summary": "Ein Roboter sucht seinen Hund."}
    text = (songs / "im-all" / "film.md").read_text(encoding="utf-8")
    assert "- Grundstimmung: abenteuerlich, fröhlich" in text
    assert "im-all" in [f["name"] for f in tools.films()]


def test_create_film_needs_nothing(songs: Path) -> None:
    """Everything is optional: no title, no story, no mood still makes a film."""
    info = tools.create_film()
    assert (info["name"], info["title"]) == ("film-1", "Film 1")
    text = (songs / "film-1" / "film.md").read_text(encoding="utf-8")
    assert text == tools.film_notes_text("Film 1")
    assert tools.ABOUT_OPEN in text and text.count("noch offen") == 3
    assert info["summary"] == tools.ABOUT_OPEN  # the friendly hint shows up as the tooltip
    assert tools.create_film("", "", [])["title"] == "Film 2"


def test_create_film_cleans_what_comes_in(songs: Path) -> None:
    info = tools.create_film("Die\nNacht\x00 im   Wald\n# Hack", "x" * 900,
                             ["gruselig", "x1", "a" * 21, "gruselig", 3, "ab-cd", "<b>", "traurig", "lustig"])
    assert info["title"] == "Die Nacht im Wald # Hack"  # one line: no extra heading sneaks in
    text = (songs / info["name"] / "film.md").read_text(encoding="utf-8")
    assert text.splitlines()[0] == "# Die Nacht im Wald # Hack"
    assert "x" * tools.FILM_ABOUT_MAX in text and "x" * (tools.FILM_ABOUT_MAX + 1) not in text
    assert "- Grundstimmung: gruselig, ab-cd, traurig, lustig\n" in text
    assert tools.create_film(123, None, "gruselig")["title"] == "Film 1"  # wrong types: just empty


def test_create_film_twice_same_title(songs: Path) -> None:
    assert tools.create_film("Piraten")["name"] == "piraten-2"  # songs/piraten/ is already a film
    assert tools.create_film("Piraten")["name"] == "piraten-3"
    assert (songs / "piraten" / "01-vorspann.ly").exists()  # the old film is untouched


# --- render: which songs ---------------------------------------------------------------


def test_no_args_renders_all_songs_with_films(songs: Path) -> None:
    assert len(resolve_songs([])) == 6


@pytest.mark.parametrize("arg", ["nachtwald", "nachtwald/", "songs/nachtwald"])
def test_film_name_renders_the_whole_film(songs: Path, arg: str) -> None:
    assert ids(resolve_songs([arg])) == ["nachtwald/01-vorspann", "nachtwald/02-jagd"]


@pytest.mark.parametrize("arg", ["nachtwald/02-jagd", "songs/nachtwald/02-jagd.ly", "nachtwald/02-jagd.ly", "02-jagd"])
def test_one_song_of_a_film(songs: Path, arg: str) -> None:
    assert ids(resolve_songs([arg])) == ["nachtwald/02-jagd"]


def test_loose_song_wins_over_film_song(songs: Path) -> None:
    assert ids(resolve_songs(["messer"])) == ["messer"]


def test_ambiguous_name_asks_for_the_film(songs: Path) -> None:
    with pytest.raises(SongError, match="mehreren Filmen.*nachtwald/01-vorspann.*piraten/01-vorspann"):
        resolve_songs(["01-vorspann"])


def test_unknown_film_does_not_guess(songs: Path) -> None:
    with pytest.raises(SongError, match="nicht gefunden"):
        resolve_songs(["gibtsnicht/02-jagd"])


def test_empty_film(songs: Path) -> None:
    with pytest.raises(SongError, match="noch keine Songs"):
        resolve_songs(["leer"])


@pytest.mark.parametrize("pattern", ["nachtwald/*", "songs/nachtwald/*.ly", "nachtwald/0*"])
def test_pattern_stays_in_its_film(songs: Path, pattern: str) -> None:
    # before films, the fallback kept only `*` and rendered every song in songs/
    assert ids(resolve_songs([pattern])) == ["nachtwald/01-vorspann", "nachtwald/02-jagd"]


def test_pattern_from_another_folder(songs: Path, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.chdir(tmp_path)
    assert ids(resolve_songs(["piraten/*"])) == ["piraten/01-vorspann", "piraten/messer"]
    assert ids(resolve_songs(["songs/*.ly"])) == ["band", "messer"]


def test_pattern_only_finds_songs(songs: Path) -> None:
    (songs.parent / "README.ly").write_text(SONG, encoding="utf-8")  # .ly outside songs/
    assert "README" not in ids(resolve_songs(["**/*.ly"]))
    with pytest.raises(SongError, match="Nichts gefunden"):
        resolve_songs(["nachtwald/*.md"])


def test_each_song_once(songs: Path) -> None:
    assert ids(resolve_songs(["nachtwald", "nachtwald/02-jagd"])) == ["nachtwald/01-vorspann", "nachtwald/02-jagd"]


# --- render: where the files go --------------------------------------------------------


def test_output_mirrors_the_film(songs: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """PDF/MIDI from LilyPond, WAV from FluidSynth, MP3 from ffmpeg: all under output/<film>/."""
    out = songs.parent / "output"
    seen: list[list[str]] = []

    def fake_run(cmd, check=True, **kw):
        cmd = [str(c) for c in cmd]
        seen.append(cmd)
        if "-o" in cmd and "--pdf" in cmd:  # lilypond: write into the work folder
            base = songs.parent / cmd[cmd.index("-o") + 1]
            Path(f"{base}.pdf").write_bytes(b"%PDF-1.4")
            Path(f"{base}.midi").write_bytes(b"MThd")
        elif cmd[1:3] == ["-ni", "-q"]:  # fluidsynth
            (songs.parent / cmd[cmd.index("-F") + 1]).write_bytes(b"RIFF")
        elif cmd[-1].endswith(".mp3"):  # ffmpeg encode
            (songs.parent / cmd[-1]).write_bytes(b"ID3")

        class R:
            returncode = 0
            stderr = "Summary:\n I: -16.0 LUFS\n Duration: 00:00:20.00\n"
        return R()

    monkeypatch.setattr(render_mod, "run", fake_run)
    monkeypatch.setattr(render_mod.sandbox, "wrap", lambda argv, **kw: argv)
    monkeypatch.setattr(render_mod, "lilypond_exe", lambda: "lilypond")
    monkeypatch.setattr(render_mod, "fluidsynth_exe", lambda: "fluidsynth")
    monkeypatch.setattr(render_mod, "ffmpeg_exe", lambda: "ffmpeg")

    mp3 = render_mod.render(songs / "nachtwald" / "01-vorspann.ly", Path("x.sf2"), -16.0)
    assert mp3 == out / "nachtwald" / "01-vorspann.mp3"
    assert (out / "nachtwald" / "01-vorspann.pdf").exists()
    assert not (out / "01-vorspann.mp3").exists()
    assert not list(out.glob(".work-*")), "Arbeitsordner aufgeräumt"
    assert any(".work-nachtwald~01-vorspann" in c for cmd in seen for c in cmd)
    # the same song name in another film lands in its own folder
    render_mod.render(songs / "piraten" / "01-vorspann.ly", Path("x.sf2"), -16.0)
    assert (out / "piraten" / "01-vorspann.mp3").exists()
    assert (out / "nachtwald" / "01-vorspann.mp3").exists()


def test_same_name_in_two_films_does_not_block(songs: Path) -> None:
    out = songs.parent / "output"
    with song_lock(tools.key("nachtwald/01-vorspann")):
        with song_lock(tools.key("piraten/01-vorspann")):
            assert sorted(p.name for p in out.glob(".*.lock")) == [
                ".nachtwald~01-vorspann.lock", ".piraten~01-vorspann.lock"]
    assert not list(out.glob(".*.lock"))


def test_film_folder_name_is_safe_for_output() -> None:
    """Film names end up as folder names in output/ and in program arguments on Windows."""
    for bad in (".studio", "Film 1", "über", "a/b", "-x", "x" * 49, "a\n"):
        assert not tools.FILM_RE.match(bad), bad
    assert os.sep not in "nachtwald~01-vorspann"
