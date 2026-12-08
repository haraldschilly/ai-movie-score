"""The studio tools (actions.py) do exactly one thing each, with no shell in between."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from filmmusik import tools
from filmmusik.studio import actions


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    songs = tmp_path / "songs"
    (songs / "nachtwald").mkdir(parents=True)
    (songs / "band.ly").write_text("{ c'1 }\n", encoding="utf-8")
    (songs / "nachtwald" / "01-vorspann.ly").write_text("{ c'1 }\n", encoding="utf-8")
    (songs / "nachtwald" / "02-jagd.ly").write_text("{ c'1 }\n", encoding="utf-8")
    (tmp_path / "AGENTS.md").write_text("geheim\n", encoding="utf-8")
    git = ["git", "-c", "user.name=T", "-c", "user.email=t@example.org"]
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run([*git, "add", "."], cwd=tmp_path, check=True)
    subprocess.run([*git, "commit", "-qm", "start"], cwd=tmp_path, check=True)
    monkeypatch.setattr(actions, "ROOT", tmp_path)
    monkeypatch.setattr(actions, "SONGS", songs)
    monkeypatch.setattr(tools, "SONGS", songs)
    monkeypatch.setenv("GIT_AUTHOR_NAME", "T")
    monkeypatch.setenv("GIT_AUTHOR_EMAIL", "t@example.org")
    monkeypatch.setenv("GIT_COMMITTER_NAME", "T")
    monkeypatch.setenv("GIT_COMMITTER_EMAIL", "t@example.org")
    return tmp_path


def _log(repo: Path) -> list[str]:
    out = subprocess.run(["git", "log", "--format=%s", "--name-only"], cwd=repo, capture_output=True, text=True)
    return out.stdout.split()


def test_save_take_commits_only_the_song(repo: Path) -> None:
    (repo / "songs" / "band.ly").write_text("{ d'1 }\n", encoding="utf-8")
    (repo / "AGENTS.md").write_text("geändert\n", encoding="utf-8")
    subprocess.run(["git", "add", "AGENTS.md"], cwd=repo, check=True)  # an adult's staged work
    ok, text = actions.run("save_take", {"song": "band", "message": "--amend; $(rm -rf /) #x"})
    assert ok, text
    last = subprocess.run(["git", "show", "--name-only", "--format=%s", "HEAD"], cwd=repo,
                          capture_output=True, text=True).stdout.split("\n")
    assert last[0] == "--amend; $(rm -rf /) #x"          # the message is just text
    assert "songs/band.ly" in last and "AGENTS.md" not in last
    assert "AGENTS.md" in subprocess.run(["git", "diff", "--cached", "--name-only"], cwd=repo,
                                         capture_output=True, text=True).stdout  # still staged, untouched


def test_save_take_without_changes(repo: Path) -> None:
    ok, text = actions.run("save_take", {"song": "band", "message": "nichts"})
    assert ok and "Nichts Neues" in text


def test_history_diff_and_old_version(repo: Path) -> None:
    (repo / "songs" / "band.ly").write_text("{ e'1 }\n", encoding="utf-8")
    assert actions.run("save_take", {"song": "band", "message": "band: e"})[0]
    ok, hist = actions.run("song_history", {"song": "band"})
    assert ok and "band: e" in hist and "start" in hist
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
    monkeypatch.setattr(actions, "ROOT", tmp_path)
    monkeypatch.setattr(actions, "SONGS", tmp_path / "songs")
    monkeypatch.setattr(tools, "SONGS", tmp_path / "songs")
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path.parent))
    ok, text = actions.run("save_take", {"song": "band", "message": "x"})
    assert ok and "keinen Git-Verlauf" in text


# --- review of #12 -------------------------------------------------------------------------

def test_no_commit_into_a_repo_further_up(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Project unzipped inside a home folder that is itself a git repo: never commit there."""
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    project = tmp_path / "kid"
    (project / "songs").mkdir(parents=True)
    (project / "songs" / "x.ly").write_text("{ c'1 }", encoding="utf-8")
    monkeypatch.setattr(actions, "ROOT", project)
    monkeypatch.setattr(actions, "SONGS", project / "songs")
    monkeypatch.setattr(tools, "SONGS", project / "songs")
    ok, text = actions.run("save_take", {"song": "x", "message": "x"})
    assert ok and "keinen Git-Verlauf" in text
    assert subprocess.run(["git", "log"], cwd=tmp_path, capture_output=True).returncode != 0  # still no commit


def test_nothing_new_with_untracked_files(repo: Path) -> None:
    (repo / "notizen.txt").write_text("x", encoding="utf-8")
    assert actions.run("save_take", {"song": "band", "message": "x"}) == (True, actions.NOTHING_NEW)


def test_save_without_git_identity(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    home = repo.parent / "leeres-home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(home))
    (repo / "songs" / "band.ly").write_text("{ g'1 }\n", encoding="utf-8")
    ok, text = actions.run("save_take", {"song": "band", "message": "band: g"})
    assert ok, text
    author = subprocess.run(["git", "log", "-1", "--format=%an"], cwd=repo, capture_output=True, text=True).stdout
    assert author.strip() == "Klangbrücke-Studio"


def test_git_env_of_the_starting_shell_is_ignored(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GIT_DIR", "/nowhere")
    ok, hist = actions.run("song_history", {"song": "band"})
    assert ok and "start" in hist


def test_old_version_is_exactly_the_file(repo: Path) -> None:
    ok, text = actions.run("old_song_version", {"song": "band", "revision": "HEAD"})
    assert (ok, text) == (True, "{ c'1 }\n")


@pytest.mark.parametrize("args", [{"song": "Band"}, {"song": "band", "lufs": True}])
def test_parameter_edges(repo: Path, args: dict) -> None:
    assert actions.problem("render_song", args)
    assert actions.problem("song_history", {"count": True})
    assert actions.problem("save_take", {"song": "band", "message": "a\x00b"})


# --- second review of #12 --------------------------------------------------------------------

def test_new_song_is_saved_even_if_untracked_files_are_hidden(repo: Path) -> None:
    subprocess.run(["git", "config", "status.showUntrackedFiles", "no"], cwd=repo, check=True)
    (repo / "songs" / "neu.ly").write_text("{ a'1 }\n", encoding="utf-8")
    ok, text = actions.run("save_take", {"song": "neu", "message": "neu"})
    assert ok and text != actions.NOTHING_NEW, text
    assert "songs/neu.ly" in _log(repo)


def test_trailing_newline_is_not_a_name(repo: Path) -> None:
    assert actions.problem("old_song_version", {"song": "band", "revision": "HEAD\n"})
    assert actions.problem("render_song", {"song": "band\n"})


# --- films: songs/<film>/<song>.ly, ID `film/song` ---------------------------------------------

def _last_commit(repo: Path) -> list[str]:
    return subprocess.run(["git", "show", "--name-only", "--format=%s", "HEAD"], cwd=repo,
                          capture_output=True, text=True).stdout.split("\n")


def test_save_take_of_a_film_song_includes_film_md(repo: Path) -> None:
    film = repo / "songs" / "nachtwald"
    (film / "01-vorspann.ly").write_text("{ d'1 }\n", encoding="utf-8")
    (film / "02-jagd.ly").write_text("{ e'1 }\n", encoding="utf-8")  # another song: not part of this take
    (film / "film.md").write_text("# Die Nacht im Wald\n", encoding="utf-8")
    ok, text = actions.run("save_take", {"song": "nachtwald/01-vorspann", "message": "nachtwald/01-vorspann: d"})
    assert ok, text
    last = _last_commit(repo)
    assert last[0] == "nachtwald/01-vorspann: d"
    assert "songs/nachtwald/01-vorspann.ly" in last and "songs/nachtwald/film.md" in last
    assert "songs/nachtwald/02-jagd.ly" not in last


def test_save_take_of_a_film_song_without_film_md(repo: Path) -> None:
    (repo / "songs" / "nachtwald" / "02-jagd.ly").write_text("{ f'1 }\n", encoding="utf-8")
    ok, text = actions.run("save_take", {"song": "nachtwald/02-jagd", "message": "nachtwald/02-jagd: f"})
    assert ok, text
    assert [f for f in _last_commit(repo)[1:] if f] == ["songs/nachtwald/02-jagd.ly"]


def test_only_film_md_changed_is_saved_too(repo: Path) -> None:
    (repo / "songs" / "nachtwald" / "film.md").write_text("# Neu\n", encoding="utf-8")
    ok, text = actions.run("save_take", {"song": "nachtwald/01-vorspann", "message": "Filmmappe"})
    assert ok and text != actions.NOTHING_NEW
    assert "songs/nachtwald/film.md" in _last_commit(repo)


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
