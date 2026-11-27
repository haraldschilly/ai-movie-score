"""The studio chat's child lock (check_tool): what Claude may and may not do.

Every bypass found in review is a case below. When you allow something new in
chat.py, add both the allowed command and the nearest dangerous variant.
"""

from __future__ import annotations

from typing import Any

import pytest

from filmmusik.studio.chat import check_tool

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
