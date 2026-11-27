"""Check a `.ly` file before LilyPond runs it.

A `.ly` file is a program: `#(…)` and `$…` run Scheme code, and Scheme can start
shell commands (`#(system "…")`) or read and write any file. LilyPond's old
`-dsafe` mode was removed in 2.23.12, so we check the source ourselves.

Allowed is plain music: Scheme *values* after `#` (`##f`, `#1`, `#-2.5`, `#'sym`,
`#'(a b)`, `#"text"`, `#red`, `#UP`, `#\\a`). Not allowed: Scheme calls and other
code (`#(`, `` #` ``, `#,`, `#{`, `$`), `\\include`, and commands that read files or
choose where output goes. Strings and comments are skipped.

This is a deny-by-default check for the `#` forms, not a sandbox; if a song really
needs Scheme code, a grown-up renders it by hand.
"""

from __future__ import annotations

import re
from pathlib import Path

# after "#": what may follow (a value, not code)
_VALUE_START = re.compile(r"""[#'"\\0-9\-A-Za-z]""")
# backslash commands that read files or redirect output
_BLOCKED_COMMANDS = {
    "include", "verbatim-file", "epsfile", "image", "postscript", "bookOutputName", "bookOutputSuffix",
}
_BLOCKED_WORDS = ("output-filename", "output-suffix")


class UnsafeLy(ValueError):
    def __init__(self, line: int, col: int, what: str) -> None:
        super().__init__(f"Zeile {line}: {what}")
        self.line, self.col, self.what = line, col, what


def check_source(src: str) -> None:
    """Raise UnsafeLy at the first construct that could run code."""
    i, n = 0, len(src)
    line_starts = [0] + [m.end() for m in re.finditer("\n", src)]

    def fail(pos: int, what: str) -> None:
        import bisect
        ln = bisect.bisect_right(line_starts, pos)
        raise UnsafeLy(ln, pos - line_starts[ln - 1] + 1, what)

    while i < n:
        c = src[i]
        if src.startswith("%{", i):                       # block comment
            end = src.find("%}", i + 2)
            i = n if end < 0 else end + 2
            continue
        if c == "%":                                       # line comment
            end = src.find("\n", i)
            i = n if end < 0 else end + 1
            continue
        if c == '"':                                       # string
            i += 1
            while i < n and src[i] != '"':
                i += 2 if src[i] == "\\" else 1
            i += 1
            continue
        if c == "$":
            fail(i, "„$“ startet Scheme-Code, das ist hier nicht erlaubt")
        if c == "#":
            nxt = src[i + 1] if i + 1 < n else ""
            if not _VALUE_START.match(nxt):
                fail(i, f"„#{nxt}“ startet Scheme-Code, das ist hier nicht erlaubt")
            if nxt == "#":                                 # ##t / ##f / ##x…
                i += 2
                continue
            if nxt == "'":                                 # quoted data: skip a balanced list
                i += 2
                if i < n and src[i] == "(":
                    depth = 0
                    while i < n:
                        ch = src[i]
                        if ch == '"':
                            i += 1
                            while i < n and src[i] != '"':
                                i += 2 if src[i] == "\\" else 1
                        elif ch in "#$`,;":
                            fail(i, f"„{ch}“ in einer Scheme-Liste ist hier nicht erlaubt")
                        elif ch == "(":
                            depth += 1
                        elif ch == ")":
                            depth -= 1
                            if depth == 0:
                                i += 1
                                break
                        i += 1
                continue
            i += 1
            continue
        if c == "\\":
            m = re.match(r"\\([A-Za-z][A-Za-z-]*)", src[i:])
            if m and m.group(1) in _BLOCKED_COMMANDS:
                fail(i, f"„\\{m.group(1)}“ ist hier nicht erlaubt")
            i += len(m.group(0)) if m else 2
            continue
        if c.isascii() and c.isalpha():
            m = re.match(r"[A-Za-z][A-Za-z-]*", src[i:])
            if m.group(0) in _BLOCKED_WORDS:
                fail(i, f"„{m.group(0)}“ ist hier nicht erlaubt")
            i += len(m.group(0))
            continue
        i += 1


def check_file(path: Path) -> None:
    check_source(path.read_text(encoding="utf-8", errors="replace"))
