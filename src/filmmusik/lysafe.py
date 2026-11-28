"""Check a `.ly` file before LilyPond runs it.

A `.ly` file is a program: `#(…)` and `$…` run Scheme code, and Scheme can start
shell commands (`#(system "…")`) or read and write any file. LilyPond's old
`-dsafe` mode was removed in 2.23.12, so we check the source ourselves.

The check is an allowlist. After `#` only these Scheme *values* may follow, written
without spaces, and each must end where Guile's reader ends it (whitespace, `(`,
`)`, `"`, `;` or the end of the file), so the scanner and Guile never disagree on
where the Scheme part stops:

    ##t  ##f  ##true  ##false          booleans
    #1  #-2.5  #3/4                    numbers
    #UP  #DOWN  #CENTER  #red          a few fixed constants (directions, colours)
    #"text"                            a string
    #'center  #'(1 . 2)  #'(a "b" #t)  quoted names and flat/nested lists of those

Everything else after `#` is refused (`#(`, `# (`, `#;`, `#|`, `##u8(`, `#'[` …),
as are `$`, `\\include`, commands that read files (`\\verbatim-file`, `\\epsfile`,
`\\image`, `\\postscript`), the known ways text lands raw in PostScript or SVG (`\\with-url`,
`output-attributes`, `font-name`, `fonts`; the list may not be complete, so the Studio also
cleans the SVG and serves it inert) and anything that chooses where output goes
(`\\bookOutputName`, `output-filename`, also written as a string).

This is a check, not a sandbox; if a song really needs Scheme code, a grown-up
renders it by hand.
"""

from __future__ import annotations

import bisect
import re
from pathlib import Path

_BLOCKED_COMMANDS = {
    "include", "verbatim-file", "epsfile", "image", "postscript", "bookOutputName", "bookOutputSuffix",
    # copies its text unescaped into PostScript (Ghostscript runs with -dNOSAFER: file access)
    # and into the SVG preview (onclick=…)
    "with-url",
}
# refused anywhere: as a word, in a name and inside a text
_BLOCKED_WORDS = (
    "output-filename", "output-suffix", "bookOutputName", "bookOutputSuffix",
    # copied unescaped into SVG attributes (Studio preview): onclick=…, <style>…, <script>
    "output-attributes", "font-name", "fonts",
)
# a bare name after # is looked up, and the value could be a function that an alias
# then calls (foo = #bookOutputName  \foo "/elsewhere"); so only these plain values
_BARE_NAMES = {
    "UP", "DOWN", "LEFT", "RIGHT", "CENTER", "START", "STOP", "INF", "X", "Y",
    "black", "white", "red", "green", "blue", "cyan", "magenta", "yellow", "grey",
    "darkred", "darkgreen", "darkblue", "darkcyan", "darkmagenta", "darkyellow",
}
# where Guile's reader ends a name or number
_DELIMITERS = set(" \t\r\n\f()\";")
_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_+\-*/<>=!?:.]*")
_NUMBER = re.compile(r"-?\d+(\.\d+)?(/\d+)?")
_BOOLEANS = {"t", "f", "true", "false"}
# escapes LilyPond strings may use; anything else (\x6f, \u…) could spell a blocked word
_STRING_ESCAPES = set('"\\nt')


def _text_could_name(text: str, word: str) -> bool:
    """Could this string stand for the property `word`? LilyPond accepts strings where it
    expects a name (`"output-filename" = …`, property paths), but a name has no spaces. So
    a title like "Spaß mit fonts" is fine; anything without inner whitespace, or with the
    word next to a dot (a path like "x fonts.serif"), is refused."""
    if not re.search(r"\s", text.strip()):
        return True
    return f".{word}" in text or f"{word}." in text


class UnsafeLy(ValueError):
    def __init__(self, line: int, col: int, what: str) -> None:
        super().__init__(f"Zeile {line}: {what}")
        self.line, self.col, self.what = line, col, what


def check_source(src: str) -> None:
    """Raise UnsafeLy at the first construct that could run code or write elsewhere."""
    n = len(src)
    line_starts = [0] + [m.end() for m in re.finditer("\n", src)]

    def fail(pos: int, what: str) -> None:
        ln = bisect.bisect_right(line_starts, pos)
        raise UnsafeLy(ln, pos - line_starts[ln - 1] + 1, what)

    def atom_end(i: int) -> int:
        start = i
        while i < n and src[i] not in _DELIMITERS:
            i += 1
        for word in _BLOCKED_WORDS:
            if word in src[start:i]:
                fail(start, f"„{word}“ ist hier nicht erlaubt")
        return i

    def string_end(i: int) -> int:
        """i is at the opening quote; returns the index after the closing one."""
        start = i
        i += 1
        chars = []
        while i < n and src[i] != '"':
            if src[i] == "\\":
                if i + 1 >= n or src[i + 1] not in _STRING_ESCAPES:
                    fail(i, "dieses Sonderzeichen mit \\ ist in Texten hier nicht erlaubt")
                i += 2
                continue
            chars.append(src[i])
            i += 1
        if i >= n:
            fail(start, "Text ohne schließendes Anführungszeichen")
        text = "".join(chars)
        for word in _BLOCKED_WORDS:
            if word in text and _text_could_name(text, word):
                fail(start, f"„{word}“ ist hier nicht erlaubt")
        return i + 1

    def quoted_list_end(i: int) -> int:
        """i is at '(' after #'. Only names, numbers, strings, '.' and nested lists."""
        depth = 0
        while i < n:
            ch = src[i]
            if ch == "(":
                depth += 1
                i += 1
            elif ch == ")":
                depth -= 1
                i += 1
                if depth == 0:
                    return i
            elif ch in " \t\r\n\f":
                i += 1
            elif ch == '"':
                i = string_end(i)
            else:
                end = atom_end(i)
                atom = src[i:end]
                if not (atom in (".", "#t", "#f", "#true", "#false") or _NAME.fullmatch(atom)
                        or _NUMBER.fullmatch(atom)):
                    fail(i, f"„{atom[:20]}“ ist in einer Scheme-Liste hier nicht erlaubt")
                i = end
        fail(i, "Scheme-Liste ohne schließende Klammer")
        return i

    def scheme_value_end(i: int) -> int:
        """i is at '#'. Returns where LilyPond syntax continues."""
        j = i + 1
        nxt = src[j] if j < n else ""
        if nxt == "#":                                     # ##t ##f ##true ##false
            end = atom_end(j + 1)
            if src[j + 1:end] not in _BOOLEANS:
                fail(i, f"„{src[i:end][:20]}“ ist hier nicht erlaubt (nur ##t und ##f)")
            return end
        if nxt == '"':
            return string_end(j)
        if nxt == "'":
            k = j + 1
            if k < n and src[k] == "(":
                return quoted_list_end(k)
            end = atom_end(k)
            if not _NAME.fullmatch(src[k:end]):
                fail(i, f"„{src[i:end][:20]}“ startet Scheme-Code, das ist hier nicht erlaubt")
            return end
        end = atom_end(j)
        token = src[j:end]
        if token in _BARE_NAMES or _NUMBER.fullmatch(token):
            return end
        if _NAME.fullmatch(token):
            fail(i, f"„#{token}“ ist hier nicht erlaubt (erlaubt: Zahlen, ##t/##f, #'name, "
                    "#UP/#DOWN/#LEFT/#RIGHT/#CENTER/#X/#Y, Farben wie #red)")
        fail(i, f"„#{nxt}“ startet Scheme-Code, das ist hier nicht erlaubt")
        return end

    i = 0
    while i < n:
        c = src[i]
        if src.startswith("%{", i):                         # block comment
            end = src.find("%}", i + 2)
            i = n if end < 0 else end + 2
        elif c == "%":                                       # line comment
            m = re.compile(r"[\n\r]").search(src, i)     # LilyPond also ends it at a bare \r
            i = n if m is None else m.end()
        elif c == '"':
            i = string_end(i)
        elif c == "$":
            fail(i, "„$“ startet Scheme-Code, das ist hier nicht erlaubt")
        elif c == "#":
            i = scheme_value_end(i)
        elif c == "\\":
            m = re.match(r"\\([A-Za-z][A-Za-z-]*)", src[i:])
            if m and m.group(1) in _BLOCKED_COMMANDS:
                fail(i, f"„\\{m.group(1)}“ ist hier nicht erlaubt")
            i += len(m.group(0)) if m else 2
        elif c.isascii() and c.isalpha():
            m = re.match(r"[A-Za-z][A-Za-z-]*", src[i:])
            if m.group(0) in _BLOCKED_WORDS:
                fail(i, f"„{m.group(0)}“ ist hier nicht erlaubt")
            i += len(m.group(0))
        else:
            i += 1


def check_file(path: Path) -> None:
    check_source(path.read_text(encoding="utf-8", errors="replace"))
