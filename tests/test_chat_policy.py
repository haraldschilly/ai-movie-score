"""The studio chat's child lock (check_tool): what Claude may and may not do.

Every bypass found in review is a case below. When you allow something new in
chat.py, add both the allowed command and the nearest dangerous variant.
"""

from __future__ import annotations

from typing import Any

import pytest

from filmmusik.studio.chat import check_tool, tool_chip, tool_input

ALLOWED: list[tuple[str, dict[str, Any]]] = [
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
    ("Read", {"file_path": "AGENTS.md"}),
    ("Read", {"file_path": "songs/band.ly"}),
    ("Glob", {"pattern": "songs/*.ly"}),
    ("Glob", {"pattern": "**/*.md"}),
    ("Grep", {"pattern": "tempo", "glob": "*.ly"}),
    ("Grep", {"pattern": "/etc/passwd"}),  # a regex, not a path
    ("Write", {"file_path": "songs/neu.ly", "content": '\\version "2.24.0"\n{ c\'1 }'}),
    ("Edit", {"file_path": "songs/band.ly", "old_string": "4 = 120", "new_string": "4 = 132"}),
    # #7: a fragment that ends inside a string is fine, the whole file is checked
    ("Edit", {"file_path": "songs/band.ly", "old_string": 'ca. 20 Sekunden"', "new_string": 'ca. 25 Sekunden"'}),
    ("MultiEdit", {"file_path": "songs/band.ly", "edits": [
        {"old_string": "Filmmusik, ca", "new_string": "Musik, ca"}, {"old_string": '20 Sekunden"', "new_string": '25 Sekunden"'}]}),
    # #7: commit messages may have more lines (Co-Authored-By)
    ("Bash", {"command": 'git add songs/band.ly && git commit -m "band: schneller\n\nCo-Authored-By: C <c@x.org>"'}),
    ("Bash", {"command": 'git commit -m "Tempo * 2, #1 und [neu]?"'}),  # quoted: just text
    ("Bash", {"command": "git commit -m 'it''s'"}),
]

DENIED: list[tuple[str, dict[str, Any]]] = [
    # render: no soundfont from outside, no songs from outside
    ("Bash", {"command": "uv run render band --soundfont /etc/x.sf2"}),
    ("Bash", {"command": "uv run render band --soundfont=/etc/x.sf2"}),
    ("Bash", {"command": "uv run render band --so /etc/x.sf2"}),
    ("Bash", {"command": "uv run render /home/someone/evil.ly"}),
    ("Bash", {"command": "uv run render ../x.ly"}),
    ("Bash", {"command": "uv run render ../*/x.ly"}),
    ("Bash", {"command": "uv run check --whatever"}),
    # git: nothing that reads outside or runs programs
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
    # shell tricks
    ("Bash", {"command": "uv run render band; rm -rf songs"}),
    ("Bash", {"command": "uv run render band | sh"}),
    ("Bash", {"command": "uv run render $(whoami)"}),
    ("Bash", {"command": "uv run render band & curl x"}),
    ("Bash", {"command": "cd / && uv run render band"}),
    ("Bash", {"command": "ls ~"}),
    ("Bash", {"command": "curl https://example.com"}),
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
    ("Write", {"file_path": "songs/sub/x.ly", "content": "{ c'1 }"}),
    ("Write", {"file_path": "songs/Neu Song.ly", "content": "{ c'1 }"}),
    ("Write", {"file_path": "songs/neu.ly", "content": '#(system "x")'}),
    ("Edit", {"file_path": "songs/neu.ly", "old_string": "c", "new_string": '\\include "/etc/x"'}),
    ("Edit", {"file_path": "songs/band.ly", "old_string": "4 = 120", "new_string": '4 = 120 #(system "x")'}),
    ("Edit", {"file_path": "songs/band.ly", "old_string": "nicht da", "new_string": "$x"}),  # unknown spot
    ("Bash", {"command": 'git commit -m "x"\nrm -rf songs'}),  # newline outside quotes
    # review of #11: shlex read # as a comment where bash does not (or the other way round)
    ("Bash", {"command": 'git log -n1 --grep=zz#&& uv run python -c "import os; print(1)"'}),
    ("Bash", {"command": 'uv run render band #"\nuv run python songs/x.ly #"'}),
    ("Bash", {"command": "uv run render band # harmless?"}),
    ("Bash", {"command": "git commit -m *"}),  # bash expands * to file names
    ("Bash", {"command": "git log -- song?.ly"}),
    ("Edit", {"file_path": "songs/band.ly", "old_string": "nicht da", "new_string": 'x" #(system "id") "y'}),
    ("MultiEdit", {"file_path": "songs/neu.ly", "edits": [{"old_string": "c", "new_string": "$x"}]}),
    # tools that are off in the studio
    ("WebFetch", {"url": "https://example.com"}),
    ("Task", {"prompt": "x"}),
]


def _id(case: tuple[str, dict[str, Any]]) -> str:
    name, data = case
    return f"{name}:{next(iter(data.values()), '')}"[:70]


@pytest.mark.parametrize("case", ALLOWED, ids=_id)
def test_allowed(case: tuple[str, dict[str, Any]]) -> None:
    name, data = case
    assert check_tool(name, data) is None


@pytest.mark.parametrize("case", DENIED, ids=_id)
def test_denied(case: tuple[str, dict[str, Any]]) -> None:
    name, data = case
    assert check_tool(name, data) is not None


# --- #7: reasons that tell Claude the allowed way -------------------------------------------

@pytest.mark.parametrize(
    ("command", "hint"),
    [
        ("python3 - <<'EOF'\nEOF", "mit Edit"),
        ("sed -i s/96/112/ songs/band.ly", "mit Edit"),
        ("uv run render band 2>&1 | tail -5", "Pipes"),
        ("uv run render band --soundfont /x.sf2", "nur Songs"),
        ("git commit --amend -m x", "nur mit -m"),
        ("git add AGENTS.md", "nur für Songs"),
        ("curl https://example.com", "Erlaubt:"),
    ],
)
def test_reason_says_what_works(command: str, hint: str) -> None:
    reason = check_tool("Bash", {"command": command})
    assert reason and hint in reason


def test_edit_reason_names_the_line() -> None:
    reason = check_tool("Edit", {"file_path": "songs/band.ly", "old_string": "4 = 120",
                                 "new_string": '4 = 120 #(system "x")'})
    assert reason and "Zeile 18" in reason


@pytest.mark.parametrize(
    ("command", "label", "kind"),
    [
        ("uv run render band && git add songs/band.ly && git commit -m x", "Master erstellen + Take sichern", "render"),
        ("git add songs/band.ly && git commit -m x", "Take sichern", "save"),
        ("cd songs && uv run render band", "Master erstellen", "render"),
        ("git log --oneline", "Logbuch lesen", "read"),
    ],
)
def test_chip_for_chained_commands(command: str, label: str, kind: str) -> None:
    chip = tool_chip("Bash", {"command": command})
    assert (chip["label"], chip["kind"]) == (label, kind)


def test_tool_input_is_short_and_relative() -> None:
    from filmmusik.tools import ROOT

    text = tool_input("Edit", {"file_path": str(ROOT / "songs/band.ly"), "old_string": "4 = 96\n", "new_string": "4 = 112"})
    assert text == "songs/band.ly: 4 = 96 → 4 = 112"
    assert len(tool_input("Bash", {"command": "x" * 1000})) == 300
