"""lysafe: a .ly file must not be able to run code before LilyPond sees it.

LilyPond itself has no safe mode any more (-dsafe was removed in 2.23.12), so this
check is the only thing between a song file and a shell. Add every new trick here.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from filmmusik.lysafe import UnsafeLy, check_file, check_source
from filmmusik.tools import SONGS

SONG_FILES = sorted(SONGS.glob("*.ly"))
PAYLOAD = '#(system "touch /tmp/pwned")'

BLOCKED = {
    "scheme call": '#(system "x")',
    "scheme call after space": '\\override X.y = #(lambda (g) (system "x"))',
    "dollar call": '$(system "x")',
    "dollar variable": "\\new Staff $musik",
    "quasiquote": '#`(a ,(system "x"))',
    "unquote": '#,(system "x")',
    "lily in scheme": "#{ c'4 #}",
    "reader dot": '#.(system "x")',
    "block comment": "#|x|#",
    "hash space": '# (system "x")',
    "quoted vector": "#'#(1 2)",
    "hash in quoted list": "#'(a #(b))",
    "unquote in quoted list": "#'(a ,b)",
    "semicolon in quoted list": "#'(x ; \"\n)\n#(system \"x\") % \"",
    "include": '\\include "/etc/passwd"',
    "include without space": '\\include"x.ly"',
    "verbatim-file": '\\markup \\verbatim-file "/etc/passwd"',
    "epsfile": '\\markup \\epsfile #X #10 "/etc/x.eps"',
    "image": '\\markup \\image #X #10 "/etc/x.png"',
    "postscript": '\\markup \\postscript "0 0 moveto"',
    "bookOutputName": '\\bookOutputName "../../x"',
    "bookOutputSuffix": '\\bookOutputSuffix "../x"',
    "output-filename": '\\paper { output-filename = "x" }',
    "after a string": '\\header { title = "ok" } #(system "x")',
    "after a comment": '% harmless\n#(system "x")',
    "after a block comment": "%{ harmless %}#(system \"x\")",
}

ALLOWED = {
    "boolean": "\\override Foo.bar = ##f c'4",
    "numbers": "\\ottava #1 c'4 \\ottava #-1 \\override X.y = #-2.5",
    "symbols": "\\override Stem.direction = #UP \\override X.y = #'center",
    "pair": "\\override X.y = #'(1 . 2)",
    "string value": '\\override X.y = #"hi"',
    "char": "#\\a",
    "code in a string": '\\header { title = "Kosten: 5$ #(nix) \\include" }',
    "escaped quote in string": '\\header { title = "sagt \\"#(x)\\"" }',
    "code in comments": "% #(system \"x\")\n%{ $x \\include %}\nc'4",
    "umlauts": 'instrumentName = "Fläche" % ä ö ü ß',
    "tremolo and ottava": "c1:32 \\ottava #1 c''' \\ottava #0",
}


@pytest.mark.parametrize("src", BLOCKED.values(), ids=BLOCKED.keys())
def test_blocked(src: str) -> None:
    with pytest.raises(UnsafeLy):
        check_source(src)


@pytest.mark.parametrize("src", ALLOWED.values(), ids=ALLOWED.keys())
def test_allowed(src: str) -> None:
    check_source(src)


@pytest.mark.parametrize("song", SONG_FILES, ids=lambda p: p.stem)
def test_every_song_passes(song: Path) -> None:
    check_file(song)


@pytest.mark.parametrize("song", SONG_FILES, ids=lambda p: p.stem)
def test_payload_found_on_every_line(song: Path) -> None:
    """Real songs must not confuse the scanner: a payload at the start of any line
    (none of the songs has a multi-line string or block comment) is always found."""
    lines = song.read_text(encoding="utf-8").splitlines(keepends=True)
    for i in range(len(lines)):
        src = "".join(lines[:i]) + PAYLOAD + "\n" + "".join(lines[i:])
        with pytest.raises(UnsafeLy) as e:
            check_source(src)
        assert e.value.line == i + 1


def test_position_is_reported() -> None:
    with pytest.raises(UnsafeLy) as e:
        check_source("c'4 d'4\n  e'4 $x")
    assert (e.value.line, e.value.col) == (2, 7)
