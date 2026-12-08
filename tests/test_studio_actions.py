"""The studio tools (actions.py) do exactly one thing each, with no shell in between.

Saving and the history work on the werkstatt (werkstatt.py): the songs' own git repository in
.werkstatt/ with songs/ as its work tree. The code repo is never touched."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from filmmusik import render as render_mod
from filmmusik import tools, werkstatt
from filmmusik.studio import actions

GIT = ["git", "-c", "user.name=T", "-c", "user.email=t@example.org"]


def _use(root: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    for mod in (tools, render_mod):
        monkeypatch.setattr(mod, "SONGS", root / "songs")
        monkeypatch.setattr(mod, "ROOT", root)
    monkeypatch.setattr(actions, "ROOT", root)


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A project as the code repo has it: songs ignored there (.gitignore: songs/*)."""
    songs = tmp_path / "songs"
    (songs / "nachtwald").mkdir(parents=True)
    (songs / "band.ly").write_text("{ c'1 }\n", encoding="utf-8")
    (songs / "nachtwald" / "01-vorspann.ly").write_text("{ c'1 }\n", encoding="utf-8")
    (songs / "nachtwald" / "02-jagd.ly").write_text("{ c'1 }\n", encoding="utf-8")
    (tmp_path / "AGENTS.md").write_text("geheim\n", encoding="utf-8")
    (tmp_path / ".gitignore").write_text("songs/*\n.werkstatt/\n", encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run([*GIT, "add", "."], cwd=tmp_path, check=True)
    subprocess.run([*GIT, "commit", "-qm", "code"], cwd=tmp_path, check=True)
    _use(tmp_path, monkeypatch)
    assert werkstatt.open_werkstatt() is None
    return tmp_path


def _w(repo: Path, *args: str) -> str:
    """git in the werkstatt, as a person would call it."""
    return subprocess.run(["git", f"--git-dir={repo / '.werkstatt'}", f"--work-tree={repo / 'songs'}", *args],
                          cwd=repo / "songs", capture_output=True, text=True).stdout


def _last_commit(repo: Path) -> list[str]:
    return _w(repo, "show", "--name-only", "--format=%s", "HEAD").split("\n")


def _code_log(repo: Path) -> list[str]:
    return subprocess.run(["git", "log", "--format=%s"], cwd=repo, capture_output=True, text=True).stdout.split()


def test_werkstatt_opens_with_every_song(repo: Path) -> None:
    last = _last_commit(repo)
    assert last[0] == werkstatt.OPENED
    assert {"band.ly", "nachtwald/01-vorspann.ly", "nachtwald/02-jagd.ly"} <= set(last)
    assert "core.worktree" not in _w(repo, "config", "--list")  # the project folder may move
    assert _code_log(repo) == ["code"]


def test_save_take_commits_only_the_song(repo: Path) -> None:
    (repo / "songs" / "band.ly").write_text("{ d'1 }\n", encoding="utf-8")
    (repo / "songs" / "nachtwald" / "02-jagd.ly").write_text("{ d'1 }\n", encoding="utf-8")
    _w(repo, "add", "nachtwald/02-jagd.ly")  # staged, but not part of this take
    (repo / "AGENTS.md").write_text("geändert\n", encoding="utf-8")
    subprocess.run(["git", "add", "AGENTS.md"], cwd=repo, check=True)  # an adult's staged work
    ok, text = actions.run("save_take", {"song": "band", "message": "--amend; $(rm -rf /) #x"})
    assert ok, text
    last = _last_commit(repo)
    assert last[0] == "--amend; $(rm -rf /) #x"          # the message is just text
    assert [f for f in last[1:] if f] == ["band.ly"]
    assert "nachtwald/02-jagd.ly" in _w(repo, "diff", "--cached", "--name-only")  # still staged
    # the code repo: no commit, the adult's staged work untouched
    assert _code_log(repo) == ["code"]
    assert "AGENTS.md" in subprocess.run(["git", "diff", "--cached", "--name-only"], cwd=repo,
                                         capture_output=True, text=True).stdout


def test_save_take_without_changes(repo: Path) -> None:
    ok, text = actions.run("save_take", {"song": "band", "message": "nichts"})
    assert ok and text == werkstatt.NOTHING_NEW


def test_history_diff_and_old_version(repo: Path) -> None:
    (repo / "songs" / "band.ly").write_text("{ e'1 }\n", encoding="utf-8")
    assert actions.run("save_take", {"song": "band", "message": "band: e"})[0]
    ok, hist = actions.run("song_history", {"song": "band"})
    assert ok and "band: e" in hist and werkstatt.OPENED in hist
    ok, old = actions.run("old_song_version", {"song": "band", "revision": "HEAD~1"})
    assert ok and old.strip() == "{ c'1 }"
    (repo / "songs" / "band.ly").write_text("{ f'1 }\n", encoding="utf-8")
    ok, diff = actions.run("song_diff", {"song": "band"})
    assert ok and "+{ f'1 }" in diff
    ok, diff = actions.run("song_diff", {"song": "band", "revision": "HEAD~1"})
    assert ok and "-{ c'1 }" in diff


@pytest.mark.parametrize(
    ("action", "args"),
    [
        ("old_song_version", {"song": "band", "revision": "HEAD:AGENTS.md"}),
        ("old_song_version", {"song": "../AGENTS", "revision": "HEAD"}),
        ("song_diff", {"song": "band", "revision": "--output=x"}),
        ("render_song", {"song": "AGENTS"}),
    ],
)
def test_nothing_outside_songs(repo: Path, action: str, args: dict) -> None:
    ok, text = actions.run(action, args)
    assert not ok and "geheim" not in text


def test_render_runs_render_without_a_shell(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls = []
    monkeypatch.setattr(actions, "_run", lambda argv, timeout=300: (calls.append(argv), (0, "fertig"))[1])
    assert actions.run("render_song", {"song": "band", "lufs": -18}) == (True, "fertig")
    assert calls == [[sys.executable, "-m", "filmmusik.render", "band", "--lufs", "-18"]]


def test_without_git(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "songs").mkdir()
    (tmp_path / "songs" / "band.ly").write_text("{ c'1 }", encoding="utf-8")
    _use(tmp_path, monkeypatch)
    nothing = tmp_path / "leer"
    nothing.mkdir()
    monkeypatch.setenv("PATH", str(nothing))  # no git program anywhere
    for action, args in (("save_take", {"song": "band", "message": "x"}), ("song_history", {})):
        ok, text = actions.run(action, args)
        assert (ok, text) == (True, werkstatt.NO_GIT)
    assert not (tmp_path / ".werkstatt").exists()


def test_a_zip_download_gets_a_history_too(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """No code repo (project unzipped), even inside a home folder kept in git: the werkstatt
    is the only repository saving writes to."""
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    project = tmp_path / "kid"
    (project / "songs").mkdir(parents=True)
    (project / "songs" / "x.ly").write_text("{ c'1 }", encoding="utf-8")
    (project / "songs" / "y.ly").write_text("{ c'1 }", encoding="utf-8")
    _use(project, monkeypatch)
    ok, text = actions.run("save_take", {"song": "x", "message": "x: d"})
    assert ok, text
    assert not (project / ".git").exists()
    assert subprocess.run(["git", "log"], cwd=tmp_path, capture_output=True).returncode != 0  # still no commit
    # the first take keeps its message; the opening holds the other songs
    assert actions.run("song_history", {"song": "x"})[1].split("  ")[-1] == "x: d"
    ok, hist = actions.run("song_history", {})
    assert ok and hist.count("\n") == 1 and werkstatt.OPENED in hist


def test_only_songs_and_film_notes_go_in(repo: Path) -> None:
    (repo / "songs" / "notizen.txt").write_text("x", encoding="utf-8")
    (repo / "songs" / "band.ly~").write_text("x", encoding="utf-8")
    assert actions.run("save_take", {"song": "band", "message": "x"}) == (True, werkstatt.NOTHING_NEW)
    _w(repo, "add", "-A")
    assert _w(repo, "status", "--porcelain") == ""


def test_save_without_git_identity(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    home = repo.parent / "leeres-home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(home))
    (repo / "songs" / "band.ly").write_text("{ g'1 }\n", encoding="utf-8")
    ok, text = actions.run("save_take", {"song": "band", "message": "band: g"})
    assert ok, text
    assert _w(repo, "log", "-1", "--format=%an").strip() == "Klangbrücke-Studio"


def test_git_env_of_the_starting_shell_is_ignored(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GIT_DIR", "/nowhere")
    monkeypatch.setenv("GIT_WORK_TREE", "/nowhere")
    ok, hist = actions.run("song_history", {"song": "band"})
    assert ok and werkstatt.OPENED in hist


def test_old_version_is_exactly_the_file(repo: Path) -> None:
    ok, text = actions.run("old_song_version", {"song": "band", "revision": "HEAD"})
    assert (ok, text) == (True, "{ c'1 }\n")


@pytest.mark.parametrize("args", [{"song": "Band"}, {"song": "band", "lufs": True}])
def test_parameter_edges(repo: Path, args: dict) -> None:
    assert actions.problem("render_song", args)
    assert actions.problem("song_history", {"count": True})
    assert actions.problem("save_take", {"song": "band", "message": "a\x00b"})


def test_new_song_is_saved_even_if_untracked_files_are_hidden(repo: Path) -> None:
    _w(repo, "config", "status.showUntrackedFiles", "no")
    (repo / "songs" / "neu.ly").write_text("{ a'1 }\n", encoding="utf-8")
    ok, text = actions.run("save_take", {"song": "neu", "message": "neu"})
    assert ok and text != werkstatt.NOTHING_NEW, text
    assert "neu.ly" in _last_commit(repo)


def test_trailing_newline_is_not_a_name(repo: Path) -> None:
    assert actions.problem("old_song_version", {"song": "band", "revision": "HEAD\n"})
    assert actions.problem("render_song", {"song": "band\n"})


def test_no_versions_yet(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "songs").mkdir()
    _use(tmp_path, monkeypatch)
    assert werkstatt.history() == (True, werkstatt.NO_VERSIONS)


# --- films: songs/<film>/<song>.ly, ID `film/song` ---------------------------------------------

def test_save_take_of_a_film_song_includes_film_md(repo: Path) -> None:
    film = repo / "songs" / "nachtwald"
    (film / "01-vorspann.ly").write_text("{ d'1 }\n", encoding="utf-8")
    (film / "02-jagd.ly").write_text("{ e'1 }\n", encoding="utf-8")  # another song: not part of this take
    (film / "film.md").write_text("# Die Nacht im Wald\n", encoding="utf-8")
    ok, text = actions.run("save_take", {"song": "nachtwald/01-vorspann", "message": "nachtwald/01-vorspann: d"})
    assert ok, text
    last = _last_commit(repo)
    assert last[0] == "nachtwald/01-vorspann: d"
    assert "nachtwald/01-vorspann.ly" in last and "nachtwald/film.md" in last
    assert "nachtwald/02-jagd.ly" not in last


def test_save_take_of_a_film_song_without_film_md(repo: Path) -> None:
    (repo / "songs" / "nachtwald" / "02-jagd.ly").write_text("{ f'1 }\n", encoding="utf-8")
    ok, text = actions.run("save_take", {"song": "nachtwald/02-jagd", "message": "nachtwald/02-jagd: f"})
    assert ok, text
    assert [f for f in _last_commit(repo)[1:] if f] == ["nachtwald/02-jagd.ly"]


def test_only_film_md_changed_is_saved_too(repo: Path) -> None:
    (repo / "songs" / "nachtwald" / "film.md").write_text("# Neu\n", encoding="utf-8")
    ok, text = actions.run("save_take", {"song": "nachtwald/01-vorspann", "message": "Filmmappe"})
    assert ok and text != werkstatt.NOTHING_NEW
    assert "nachtwald/film.md" in _last_commit(repo)


def test_film_song_history_and_old_version(repo: Path) -> None:
    sid = "nachtwald/01-vorspann"
    (repo / "songs" / "nachtwald" / "01-vorspann.ly").write_text("{ g'1 }\n", encoding="utf-8")
    assert actions.run("save_take", {"song": sid, "message": f"{sid}: g"})[0]
    ok, hist = actions.run("song_history", {"song": sid})
    assert ok and f"{sid}: g" in hist
    ok, old = actions.run("old_song_version", {"song": sid, "revision": "HEAD~1"})
    assert (ok, old) == (True, "{ c'1 }\n")
    ok, diff = actions.run("song_diff", {"song": sid, "revision": "HEAD~1"})
    assert ok and "+{ g'1 }" in diff


def test_render_a_film_song(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls = []
    monkeypatch.setattr(actions, "_run", lambda argv, timeout=300: (calls.append(argv), (0, "fertig"))[1])
    assert actions.run("render_song", {"song": "nachtwald/02-jagd"}) == (True, "fertig")
    assert calls == [[sys.executable, "-m", "filmmusik.render", "nachtwald/02-jagd"]]


@pytest.mark.parametrize("song", [
    "nachtwald/../band", "nachtwald/gibtsnicht", "a/b/c", "/band", "nachtwald/", "Nachtwald/01-vorspann",
    "nachtwald/01-vorspann\n", "nachtwald~01-vorspann", "02-jagd",
])
def test_film_song_names(repo: Path, song: str) -> None:
    assert actions.problem("render_song", {"song": song})
    assert actions.problem("save_take", {"song": song, "message": "x"})


# --- uv run sichern / uv run verlauf ------------------------------------------------------------

def test_sichern_and_verlauf(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (repo / "songs" / "band.ly").write_text("{ a'1 }\n", encoding="utf-8")
    werkstatt.sichern_main(["songs/band.ly", "band: a"])  # a path works as with render
    assert "band: a" in capsys.readouterr().out
    werkstatt.verlauf_main(["band"])
    out = capsys.readouterr().out
    assert "band: a" in out and werkstatt.OPENED in out
    werkstatt.verlauf_main(["band", "HEAD~1"])
    assert capsys.readouterr().out == "{ c'1 }\n"
    assert _code_log(repo) == ["code"]


def test_sichern_a_whole_film(repo: Path) -> None:
    for name in ("01-vorspann", "02-jagd"):
        (repo / "songs" / "nachtwald" / f"{name}.ly").write_text("{ b'1 }\n", encoding="utf-8")
    (repo / "songs" / "nachtwald" / "film.md").write_text("# Nachtwald\n", encoding="utf-8")
    werkstatt.sichern_main(["nachtwald", "nachtwald: alles in h"])
    assert set(_last_commit(repo)[1:]) - {""} == {"nachtwald/01-vorspann.ly", "nachtwald/02-jagd.ly",
                                                   "nachtwald/film.md"}


@pytest.mark.parametrize("argv", [["gibtsnicht", "x"], ["band", " "], ["*.ly", "x"]])
def test_sichern_refuses(repo: Path, argv: list[str]) -> None:
    with pytest.raises(SystemExit) as e:
        werkstatt.sichern_main(argv)
    assert str(e.value).startswith("Fehler")


@pytest.mark.parametrize("argv", [["nachtwald"], ["band", "--output=x"], ["band", "HEAD:../AGENTS.md"]])
def test_verlauf_refuses(repo: Path, argv: list[str], capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as e:
        werkstatt.verlauf_main(argv)
    assert e.value.code != 0 and "geheim" not in capsys.readouterr().out
