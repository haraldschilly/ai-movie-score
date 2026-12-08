"""The studio chat's child lock (check_tool): what Claude may and may not do.

There is no shell in the studio: Claude gets Read/Glob/Grep/Write/Edit and the studio tools
from actions.py (render_song, save_take, …), each with checked parameters. Every shell command,
including those that used to be allowed and every bypass found in review, is refused.
When you add a studio tool, add its allowed call and the nearest dangerous variant here.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from filmmusik.studio.chat import STUDIO_PREFIX, check_tool, tool_chip, tool_input

S = STUDIO_PREFIX

ALLOWED: list[tuple[str, dict[str, Any]]] = [
    ("Read", {"file_path": "AGENTS.md"}),
    ("Read", {"file_path": "songs/band.ly"}),
    ("Glob", {"pattern": "songs/*.ly"}),
    ("Glob", {"pattern": "**/*.md"}),
    ("Grep", {"pattern": "tempo", "glob": "*.ly"}),
    ("Grep", {"pattern": "/etc/passwd"}),  # a regex, not a path
    ("Grep", {"pattern": "tempo", "glob": "songs/*.ly"}),
    ("Glob", {"pattern": "AGENTS.md"}),
    ("Glob", {"pattern": "docs/*.md"}),
    ("Write", {"file_path": "songs/neu.ly", "content": '\\version "2.24.0"\n{ c\'1 }'}),
    # films: songs/<film>/<name>.ly (the folder may be new) and the film's film.md
    ("Write", {"file_path": "songs/sub/x.ly", "content": "{ c'1 }"}),
    ("Write", {"file_path": "songs/nachtwald/01-vorspann.ly", "content": '\\version "2.24.0"\n{ c\'1 }'}),
    ("Write", {"file_path": "songs/nachtwald/film.md", "content": "# Die Nacht im Wald\n\n## Worum geht es?\n"}),
    ("Read", {"file_path": "songs/nachtwald/film.md"}),
    ("Glob", {"pattern": "songs/**/*.ly"}),
    ("Glob", {"pattern": "songs/nachtwald/*.ly"}),
    ("Edit", {"file_path": "songs/band.ly", "old_string": "4 = 120", "new_string": "4 = 132"}),
    # #7: a fragment that ends inside a string is fine, the whole file is checked
    ("Edit", {"file_path": "songs/band.ly", "old_string": 'ca. 20 Sekunden"', "new_string": 'ca. 25 Sekunden"'}),
    ("MultiEdit", {"file_path": "songs/band.ly", "edits": [
        {"old_string": "Filmmusik, ca", "new_string": "Musik, ca"}, {"old_string": '20 Sekunden"', "new_string": '25 Sekunden"'}]}),
    # studio tools
    (S + "render_song", {"song": "band"}),
    (S + "render_song", {"song": "band", "lufs": -18}),
    (S + "save_take", {"song": "band", "message": "band: schneller\n\nCo-Authored-By: C <c@x.org>"}),
    (S + "save_take", {"song": "band", "message": "--amend; rm -rf / #$(x)"}),  # just text for git -m
    (S + "song_history", {}),
    (S + "song_history", {"song": "band", "count": 5}),
    (S + "song_diff", {"song": "band"}),
    (S + "song_diff", {"song": "band", "revision": "HEAD~2"}),
    (S + "old_song_version", {"song": "band", "revision": "3f2a9c1"}),
    (S + "check_setup", {}),
]

DENIED: list[tuple[str, dict[str, Any]]] = [
    # reading and searching outside the repo
    ("Read", {"file_path": "/etc/passwd"}),
    ("Read", {"file_path": "../secret.txt"}),
    ("Glob", {"pattern": "/home/someone/**/*.env"}),
    ("Glob", {"pattern": "../**/*"}),
    ("Glob", {"pattern": "{/etc/*,x}"}),
    ("Glob", {"pattern": "~/x"}),
    ("Glob", {"pattern": "*", "path": "/etc"}),
    ("Grep", {"pattern": "x", "glob": "/etc/*"}),
    ("Grep", {"pattern": "x", "path": "/etc"}),
    # writing: only songs, and no code in them
    ("Write", {"file_path": "AGENTS.md", "content": "x"}),
    ("Write", {"file_path": "songs/Neu Song.ly", "content": "{ c'1 }"}),
    # films: one folder level, film names like song names, only .ly and film.md
    ("Write", {"file_path": "songs/a/b/x.ly", "content": "{ c'1 }"}),
    ("Write", {"file_path": "songs/Film 1/x.ly", "content": "{ c'1 }"}),
    ("Write", {"file_path": "songs/Nachtwald/x.ly", "content": "{ c'1 }"}),
    ("Write", {"file_path": "songs/über/x.ly", "content": "{ c'1 }"}),
    ("Write", {"file_path": "songs/../x.ly", "content": "{ c'1 }"}),
    ("Write", {"file_path": "songs/f/../../x.ly", "content": "{ c'1 }"}),
    ("Write", {"file_path": "songs/.git/x.ly", "content": "{ c'1 }"}),
    ("Write", {"file_path": "songs/.studio/x.ly", "content": "{ c'1 }"}),
    ("Write", {"file_path": "songs/f/x.md", "content": "x"}),
    ("Write", {"file_path": "songs/f/film.txt", "content": "x"}),
    ("Write", {"file_path": "songs/film.md", "content": "x"}),
    ("Write", {"file_path": "songs/f/sub/film.md", "content": "x"}),
    ("Write", {"file_path": "songs/f/film.md", "content": "x" * 30_000}),
    ("Write", {"file_path": "songs/f/film.md", "content": "a\x00b"}),
    ("Write", {"file_path": "songs/f/x.ly", "content": '#(system "x")'}),
    ("Edit", {"file_path": "songs/f/x.ly", "old_string": "c", "new_string": "$x"}),
    ("Write", {"file_path": "songs/band/x.ly", "content": "{ c'1 }"}),  # film named like a song
    ("Write", {"file_path": "/etc/film.md", "content": "x"}),
    ("Write", {"file_path": "songs/neu.ly", "content": '#(system "x")'}),
    ("Edit", {"file_path": "songs/neu.ly", "old_string": "c", "new_string": '\\include "/etc/x"'}),
    ("Edit", {"file_path": "songs/band.ly", "old_string": "4 = 120", "new_string": '4 = 120 #(system "x")'}),
    ("Edit", {"file_path": "songs/band.ly", "old_string": "nicht da", "new_string": "$x"}),  # unknown spot
    ("Edit", {"file_path": "songs/band.ly", "old_string": "nicht da", "new_string": 'x" #(system "id") "y'}),
    ("MultiEdit", {"file_path": "songs/neu.ly", "edits": [{"old_string": "c", "new_string": "$x"}]}),
    # tools that are off in the studio
    ("WebFetch", {"url": "https://example.com"}),
    ("Task", {"prompt": "x"}),
    # git's own folder: its config may hold a token
    ("Read", {"file_path": ".git/config"}),
    ("Glob", {"pattern": ".git/**"}),
    ("Grep", {"pattern": "token", "path": ".git"}),
    ("Read", {"file_path": ".GIT/config"}),  # case-insensitive file systems (macOS)
    ("Grep", {"pattern": "token", "path": ".Git"}),
    ("Glob", {"pattern": ".GIT/*"}),
    # the werkstatt (the songs' history): only through the studio tools
    ("Read", {"file_path": ".werkstatt/config"}),
    ("Read", {"file_path": ".Werkstatt/HEAD"}),
    ("Grep", {"pattern": "x", "path": ".werkstatt"}),
    ("Glob", {"pattern": ".werkstatt/**"}),
    # third review: rg puts the user's glob after its own !.git, so a wildcard glob wins
    ("Grep", {"pattern": "url", "glob": "*"}),
    ("Grep", {"pattern": "url", "glob": "**"}),
    ("Grep", {"pattern": "url", "glob": "**/*"}),
    ("Grep", {"pattern": "url", "glob": "{.gi?,config}"}),
    ("Grep", {"pattern": "url", "glob": ".*/config"}),
    ("Glob", {"pattern": "**/*"}),
    ("Glob", {"pattern": "*"}),
    ("Write", {"file_path": "songs/x\n.ly", "content": "{ c'1 }"}),  # newline in a song name
    # studio tools: only real songs, revisions git cannot read as options
    (S + "render_song", {"song": "../x"}),
    (S + "render_song", {"song": "/etc/passwd"}),
    (S + "render_song", {"song": "gibtsnicht"}),
    (S + "render_song", {"song": "band", "lufs": "-16; rm"}),
    (S + "render_song", {"song": "band", "lufs": 5}),
    (S + "save_take", {"song": "band"}),
    (S + "save_take", {"song": "band", "message": ""}),
    (S + "save_take", {"song": "AGENTS", "message": "x"}),
    (S + "render_song", {"song": "nachtwald/gibtsnicht"}),
    (S + "render_song", {"song": "a/b/c"}),
    (S + "render_song", {"song": "/band"}),
    (S + "render_song", {"song": "sub/../band"}),
    (S + "render_song", {"song": "Nachtwald/x"}),
    (S + "render_song", {"song": "nachtwald\\x"}),
    (S + "song_history", {"count": 9999}),
    (S + "song_diff", {"song": "band", "revision": "--output=/tmp/x"}),
    (S + "song_diff", {"song": "band", "revision": "--no-index"}),
    (S + "old_song_version", {"song": "band"}),
    (S + "old_song_version", {"song": "band", "revision": "HEAD:../../etc/passwd"}),
    (S + "old_song_version", {"song": "band", "revision": "main"}),
    (S + "rm_rf", {}),
    ("mcp__other__tool", {}),
]

# Every shell command is refused, also the ones the old allowlist let through.
SHELL = [
    ("Bash", {"command": "uv run render band"}),
    ("Bash", {"command": "uv run render songs/band.ly"}),
    ("Bash", {"command": "uv run render songs/*.ly"}),
    ("Bash", {"command": "uv run render band --lufs -18"}),
    ("Bash", {"command": "uv run render band --lufs=-18"}),
    ("Bash", {"command": "uv run render band --open"}),
    ("Bash", {"command": "uv run check"}),
    ("Bash", {"command": "uv run check --no-download"}),
    ("Bash", {"command": 'git add songs/band.ly && git commit -m "band: Tempo 96 -> 120"'}),
    ("Bash", {"command": "cd songs && uv run render band"}),
    ("Bash", {"command": "git log --oneline -5"}),
    ("Bash", {"command": "git log -n 3 --format=%h:%s"}),
    ("Bash", {"command": "git diff songs/band.ly"}),
    ("Bash", {"command": "git diff --stat HEAD"}),
    ("Bash", {"command": "git show HEAD:songs/band.ly"}),
    ("Bash", {"command": "git status --short"}),
    ("Bash", {"command": "git diff main -- songs/band.ly"}),
    ("Bash", {"command": "git log --oneline -- songs/band.ly"}),
    ("Bash", {"command": "uv run render *.ly"}),
    ("Bash", {"command": 'git add songs/band.ly && git commit -m "band: schneller\n\nCo-Authored-By: C <c@x.org>"'}),
    ("Bash", {"command": 'git commit -m "Tempo * 2, #1 und [neu]?"'}),  # quoted: just text
    ("Bash", {"command": "git commit -m 'it''s'"}),
    ("Bash", {"command": "uv run render band --soundfont /etc/x.sf2"}),
    ("Bash", {"command": "uv run render band --soundfont=/etc/x.sf2"}),
    ("Bash", {"command": "uv run render band --so /etc/x.sf2"}),
    ("Bash", {"command": "uv run render /home/someone/evil.ly"}),
    ("Bash", {"command": "uv run render ../x.ly"}),
    ("Bash", {"command": "uv run render ../*/x.ly"}),
    ("Bash", {"command": "uv run check --whatever"}),
    ("Bash", {"command": "git diff --no-index /etc/passwd /dev/null"}),
    ("Bash", {"command": "git diff --no-ind /etc/passwd /dev/null"}),
    ("Bash", {"command": "git diff --output=/tmp/x"}),
    ("Bash", {"command": "git diff --outp=/tmp/x"}),
    ("Bash", {"command": "git log --ext-diff"}),
    ("Bash", {"command": "git show --textconv HEAD"}),
    ("Bash", {"command": "git diff /etc/hostname /dev/null"}),
    ("Bash", {"command": "git diff -- ../../.ssh/config /dev/null"}),
    ("Bash", {"command": "cd songs && git diff ../../x /dev/null"}),
    ("Bash", {"command": "git show /etc/passwd"}),
    ("Bash", {"command": "git log -- /etc"}),
    ("Bash", {"command": "uv run render *"}),
    ("Bash", {"command": "uv run render '*'"}),
    ("Bash", {"command": "uv run render docs/*"}),
    ("Bash", {"command": "git push"}),
    ("Bash", {"command": "git commit --amend -m x"}),
    ("Bash", {"command": "git add AGENTS.md"}),
    ("Bash", {"command": "uv run render band; rm -rf songs"}),
    ("Bash", {"command": "uv run render band | sh"}),
    ("Bash", {"command": "uv run render $(whoami)"}),
    ("Bash", {"command": "uv run render band & curl x"}),
    ("Bash", {"command": "cd / && uv run render band"}),
    ("Bash", {"command": "ls ~"}),
    ("Bash", {"command": "curl https://example.com"}),
    ("Bash", {"command": 'git commit -m "x"\nrm -rf songs'}),  # newline outside quotes
    ("Bash", {"command": 'git log -n1 --grep=zz#&& uv run python -c "import os; print(1)"'}),
    ("Bash", {"command": 'uv run render band #"\nuv run python songs/x.ly #"'}),
    ("Bash", {"command": "uv run render band # harmless?"}),
    ("Bash", {"command": "git commit -m *"}),  # bash expands * to file names
    ("Bash", {"command": "git log -- song?.ly"}),
]


def _id(case: tuple[str, dict[str, Any]]) -> str:
    name, data = case
    return f"{name.replace(S, '')}:{next(iter(data.values()), '')}"[:70]


@pytest.mark.parametrize("case", ALLOWED, ids=_id)
def test_allowed(case: tuple[str, dict[str, Any]]) -> None:
    name, data = case
    assert check_tool(name, data) is None


@pytest.mark.parametrize("case", DENIED + SHELL, ids=_id)
def test_denied(case: tuple[str, dict[str, Any]]) -> None:
    name, data = case
    assert check_tool(name, data) is not None


def test_shell_reason_names_the_studio_tools() -> None:
    reason = check_tool("Bash", {"command": "uv run render band"})
    assert reason and "render_song" in reason and "save_take" in reason


def test_edit_reason_names_the_line() -> None:
    reason = check_tool("Edit", {"file_path": "songs/band.ly", "old_string": "4 = 120",
                                 "new_string": '4 = 120 #(system "x")'})
    assert reason and "Zeile 18" in reason


@pytest.mark.parametrize(
    ("tool", "label", "kind"),
    [
        ("render_song", "Master erstellen", "render"),
        ("save_take", "Take sichern", "save"),
        ("song_history", "Logbuch lesen", "read"),
        ("check_setup", "Systemcheck", "read"),
    ],
)
def test_chip_for_studio_tools(tool: str, label: str, kind: str) -> None:
    chip = tool_chip(S + tool, {"song": "band"})
    assert (chip["label"], chip["kind"], chip["detail"]) == (label, kind, "BAND")


def test_tool_input_is_short_and_relative() -> None:
    from filmmusik.tools import ROOT

    text = tool_input("Edit", {"file_path": str(ROOT / "songs/band.ly"), "old_string": "4 = 96\n", "new_string": "4 = 112"})
    assert text == "songs/band.ly: 4 = 96 → 4 = 112"
    assert tool_input(S + "save_take", {"song": "band", "message": "x"}) == "save_take(song=band, message=x)"


def test_hint_names_the_tools_as_claude_must_call_them() -> None:
    """Browser test after #12: the hint said `render_song`, Claude called that and got
    "No such tool"; the SDK names them mcp__studio__…"""
    from filmmusik.studio import actions
    from filmmusik.studio.chat import STUDIO_HINWEIS

    agents = (Path(__file__).parents[1] / "AGENTS.md").read_text(encoding="utf-8")
    for name in actions.ACTIONS:
        assert f"`{S}{name}`" in STUDIO_HINWEIS
    for name in ("render_song", "save_take", "song_history"):  # the ones AGENTS.md mentions
        assert f"`{S}{name}`" in agents and f"`{name}`" not in agents


# --- films in a fake songs/ folder ---------------------------------------------------------


@pytest.fixture
def films(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    from filmmusik import tools
    from filmmusik.studio import chat

    root = tmp_path / "repo"
    songs = root / "songs"
    (songs / "nachtwald").mkdir(parents=True)
    (songs / "band.ly").write_text("{ c'1 }", encoding="utf-8")
    (songs / "nachtwald" / "01-vorspann.ly").write_text("{ c'1 }", encoding="utf-8")
    (songs / "nachtwald" / "film.md").write_text("# Die Nacht im Wald\n\nZwei Freunde.\n", encoding="utf-8")
    for mod in (tools, chat):
        monkeypatch.setattr(mod, "ROOT", root)
        monkeypatch.setattr(mod, "SONGS", songs)
    return songs


@pytest.mark.parametrize("case", [
    (S + "render_song", {"song": "nachtwald/01-vorspann"}),
    (S + "save_take", {"song": "nachtwald/01-vorspann", "message": "nachtwald/01-vorspann: neu"}),
    (S + "song_history", {"song": "nachtwald/01-vorspann"}),
    ("Edit", {"file_path": "songs/nachtwald/film.md", "old_string": "Zwei", "new_string": "Drei"}),
    ("Write", {"file_path": "songs/nachtwald/02-jagd.ly", "content": "{ c'1 }"}),
], ids=_id)
def test_film_allowed(films: Path, case: tuple[str, dict[str, Any]]) -> None:
    assert check_tool(*case) is None


def test_song_named_like_a_film_is_refused(films: Path) -> None:
    reason = check_tool("Write", {"file_path": "songs/nachtwald.ly", "content": "{ c'1 }"})
    assert reason and "schon ein Film" in reason
    reason = check_tool("Write", {"file_path": "songs/band/x.ly", "content": "{ c'1 }"})
    assert reason and "schon ein Song" in reason


def test_edit_of_film_notes_needs_the_real_text(films: Path) -> None:
    reason = check_tool("Edit", {"file_path": "songs/nachtwald/film.md", "old_string": "nicht da", "new_string": "x"})
    assert reason and "Read" in reason


def test_linked_film_folder_is_refused(films: Path, tmp_path: Path) -> None:
    outside = tmp_path / "draussen"
    outside.mkdir()
    try:
        (films / "link").symlink_to(outside, target_is_directory=True)
        (films / "nachtwald" / "spiegel.md").symlink_to(films.parent / "AGENTS.md")
    except OSError:
        pytest.skip("keine Symlinks auf diesem System")
    assert check_tool("Write", {"file_path": "songs/link/x.ly", "content": "{ c'1 }"})
    assert check_tool("Write", {"file_path": "songs/link/film.md", "content": "x"})
    assert check_tool(S + "render_song", {"song": "link/x"})


def test_chips_for_films(films: Path) -> None:
    chip = tool_chip("Write", {"file_path": "songs/nachtwald/01-vorspann.ly"})
    assert (chip["label"], chip["detail"]) == ("Noten schreiben", "NACHTWALD/01-VORSPANN")
    chip = tool_chip("Edit", {"file_path": "songs/nachtwald/film.md"})
    assert (chip["label"], chip["detail"]) == ("Filmmappe schreiben", "NACHTWALD")
    chip = tool_chip("Read", {"file_path": "songs/nachtwald/film.md"})
    assert (chip["label"], chip["detail"]) == ("Liest Filmmappe", "NACHTWALD")
    assert tool_chip(S + "render_song", {"song": "nachtwald/01-vorspann"})["detail"] == "NACHTWALD/01-VORSPANN"


def test_context_line_names_the_film(films: Path) -> None:
    from filmmusik.studio.chat import Chat

    head = Chat._prompt(None, "Hallo", {"song": "nachtwald/01-vorspann"}).splitlines()[0]  # type: ignore[arg-type]
    assert "songs/nachtwald/01-vorspann.ly" in head and "„Die Nacht im Wald“" in head
    assert "songs/nachtwald/film.md" in head
    head = Chat._prompt(None, "Neuer Song für Die Nacht im Wald: ", {"film": "nachtwald"}).splitlines()[0]  # type: ignore[arg-type]
    assert "neue Stücke kommen nach songs/nachtwald/" in head
    head = Chat._prompt(None, "x", {"film": "../etc"}).splitlines()[0]  # type: ignore[arg-type]
    assert head == "[Studio: kein Song offen]"


def test_film_notes_travel_with_every_film_message(films: Path) -> None:
    """The film.md is in the prompt itself: Claude need not remember to read it."""
    from filmmusik.studio.chat import Chat

    for ctx in ({"song": "nachtwald/01-vorspann"}, {"film": "nachtwald"},
                {"song": "nachtwald/01-vorspann", "label": "Takt 3"}):
        prompt = Chat._prompt(None, "Mach es schneller.", ctx)  # type: ignore[arg-type]
        lines = prompt.splitlines()
        assert lines[0].startswith("[Studio: ") and "Filmmappe steht unten" in lines[0]
        assert lines[1] == "--- Filmmappe songs/nachtwald/film.md (gilt für alle Stücke dieses Films) ---"
        assert lines[2:5] == ["# Die Nacht im Wald", "", "Zwei Freunde."]
        assert lines[5] == "--- Ende Filmmappe ---"
        assert prompt.endswith("\n\nMach es schneller.")  # the child's words come last


@pytest.mark.parametrize("ctx", [{"song": "band"}, {}, {"film": "../etc"}, {"film": "gibtsnicht"},
                                 {"song": "../nachtwald/01-vorspann"}])
def test_no_film_notes_outside_a_film(films: Path, ctx: dict) -> None:
    from filmmusik.studio.chat import Chat

    prompt = Chat._prompt(None, "Hallo", ctx)  # type: ignore[arg-type]
    assert "Filmmappe" not in prompt and prompt.endswith("]\nHallo")


def test_film_without_notes_says_so(films: Path) -> None:
    from filmmusik.studio.chat import Chat

    (films / "nachtwald" / "film.md").unlink()
    prompt = Chat._prompt(None, "Hallo", {"film": "nachtwald"})  # type: ignore[arg-type]
    assert "noch ohne film.md" in prompt and "--- Filmmappe" not in prompt


def test_long_film_notes_are_cut_for_the_prompt(films: Path) -> None:
    from filmmusik.studio import chat

    (films / "nachtwald" / "film.md").write_text("# Lang\n\n" + "Wald " * 3000, encoding="utf-8")
    brief = chat.film_brief("nachtwald")
    assert brief is not None and "(gekürzt, die ganze Datei liest du mit Read)" in brief
    assert len(brief) < chat.FILM_BRIEF_MAX + 300
    assert chat.film_brief("../etc") is None and chat.film_brief(None) is None  # type: ignore[arg-type]


def test_studio_hint_says_the_notes_are_optional() -> None:
    from filmmusik.studio.chat import STUDIO_HINWEIS

    assert "freiwillig" in STUDIO_HINWEIS and "Frag nicht extra" in STUDIO_HINWEIS
    assert "noch offen" in STUDIO_HINWEIS and "--- Filmmappe" in STUDIO_HINWEIS
