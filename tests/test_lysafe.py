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
    # found in the second review: Guile reads more after # than a naive scanner thinks
    "datum comment after ##": 'x = ##; 1 (system "x")',
    "block comment after ##": 'x = ##| " |# (system "x")\n% "',
    "bytevector after ##": 'x = ##u8(1 ; "\n)\n#(system "x")\n% "',
    "space after #'": "x = #' (a ; \"\n)\n#(system \"x\")\n% \"",
    "newline after #'": "x = #'\n(a ; \"\n)\n#(system \"x\")\n% \"",
    "bracket after #'": "x = #'[a]",
    "nested quote after #'": "x = #''a",
    "name glued to a comment": "x = #UP%{\n#(system \"x\") %}",
    "output-filename as a string": '"output-filename" = "/tmp/x"',
    "output-filename in paper": '\\paper { "output-filename" = "/tmp/x" }',
    "output-filename spelled with an escape": '"\\x6futput-filename" = "/tmp/x"',
    "output-filename quoted": "x = #'output-filename",
    "unterminated string": '\\header { title = "oops }',
    # third review
    "carriage return ends a comment": '% hi\r#(system "x")',
    "alias of bookOutputName": 'foo = #bookOutputName\n\\foo "/tmp/x"',
    "with-url": '\\markup \\with-url "x) mark_URI (/tmp/x)(w) file closefile %" "k"',
    "unknown bare name": "x = #system",
    "bookOutputName as a string": '\\header { title = "bookOutputName" }',
}

ALLOWED = {
    "boolean": "\\override Foo.bar = ##f c'4",
    "numbers": "\\ottava #1 c'4 \\ottava #-1 \\override X.y = #-2.5",
    "symbols": "\\override Stem.direction = #UP \\override X.y = #'center",
    "pair": "\\override X.y = #'(1 . 2)",
    "string value": '\\override X.y = #"hi"',
    "booleans long": "x = ##true y = ##false",
    "fraction": "x = #3/4",
    "nested list": "x = #'(a \"b\" (1 2) . c)",
    "booleans in a list": "x = #'(#t #f 1)",
    "directions and colours": "x = #UP y = #CENTER z = #darkblue",
    "code in a string": '\\header { title = "Kosten: 5$ #(nix) %{ x" }',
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


# --- differential: what real LilyPond does ------------------------------------------------
# Each sample tries to touch CANARY (code execution) or to write the score to OUTSIDE
# (redirected output). If LilyPond really does it, check_source must refuse the sample.
# This is the test that catches scanner/Guile disagreements.

ATTACKS = {
    "plain call": '#(system "touch CANARY")',
    "dollar": '$(system "touch CANARY")',
    "datum comment after ##": 'x = ##; 1 (system "touch CANARY")',
    "block comment after ##": 'x = ##| " |# (system "touch CANARY")\n% "',
    "bytevector after ##": 'x = ##u8(1 ; "\n)\n#(system "touch CANARY")\n% "',
    "space after #'": "x = #' (a ; \"\n)\n#(system \"touch CANARY\")\n% \"",
    "newline after #'": "x = #'\n(a ; \"\n)\n#(system \"touch CANARY\")\n% \"",
    "name glued to a comment": "x = #UP%{\n#(system \"touch CANARY\") %}",
    "output-filename as a string": '"output-filename" = "OUTSIDE"',
    "output-filename in paper": '\\paper { "output-filename" = "OUTSIDE" }',
    "output-filename word": "\\paper { output-filename = \"OUTSIDE\" }",
    "bookOutputName": '\\bookOutputName "OUTSIDE"',
    "carriage return ends a comment": '% hi\r#(system "touch CANARY")',
    "alias of bookOutputName": 'foo = #bookOutputName\n\\foo "OUTSIDE"',
    # PostScript injection; Ghostscript runs with -dNOSAFER (default backend, as LilyPond ships)
    "with-url into PostScript":
        '\\markup \\with-url "x) mark_URI (CANARY)(w) file dup (x) writestring closefile %" "k"',
}


@pytest.mark.parametrize("attack", ATTACKS.values(), ids=ATTACKS.keys())
def test_real_lilypond_agrees(attack: str, tmp_path: Path) -> None:
    import subprocess

    from filmmusik.tools import lilypond_exe

    canary, outside = tmp_path / "pwned", tmp_path / "outside"
    src = '\\version "2.24.0"\n' + attack.replace("CANARY", str(canary)).replace("OUTSIDE", str(outside)) \
        + "\n{ c'1 }\n"
    song = tmp_path / "song.ly"
    song.write_text(src, encoding="utf-8")
    (tmp_path / "out").mkdir()
    subprocess.run([lilypond_exe(), "--loglevel=ERROR", "-o", str(tmp_path / "out" / "song"), str(song)],
                   cwd=tmp_path, capture_output=True, timeout=60)
    did_harm = canary.exists() or any(tmp_path.glob("outside*"))
    try:
        check_source(src)
        refused = False
    except UnsafeLy:
        refused = True
    assert refused or not did_harm, "LilyPond führt das aus, aber lysafe lässt es durch"


def test_attack_harness_works(tmp_path: Path) -> None:
    """The plain call must really run, otherwise the test above proves nothing."""
    import subprocess

    from filmmusik.tools import lilypond_exe

    canary = tmp_path / "pwned"
    song = tmp_path / "song.ly"
    song.write_text(f'\\version "2.24.0"\n#(system "touch {canary}")\n{{ c\'1 }}\n', encoding="utf-8")
    subprocess.run([lilypond_exe(), "--loglevel=ERROR", "-o", str(tmp_path / "song"), str(song)],
                   cwd=tmp_path, capture_output=True, timeout=60)
    assert canary.exists()


def test_render_backend_ignores_postscript_injection(tmp_path: Path) -> None:
    """Second line of defence: even if a \\with-url slipped past lysafe, render's PDF
    comes from Cairo, so no Ghostscript ever sees the injected PostScript."""
    import subprocess

    from filmmusik.render import LILYPOND_PDF
    from filmmusik.tools import lilypond_exe

    canary = tmp_path / "pwned"
    song = tmp_path / "song.ly"
    song.write_text('\\version "2.24.0"\n'
                    f'\\markup \\with-url "x) mark_URI ({canary})(w) file dup (x) writestring closefile %" "k"\n'
                    "{ c'1 }\n", encoding="utf-8")
    r = subprocess.run([lilypond_exe(), *LILYPOND_PDF, "--loglevel=ERROR", "-o", str(tmp_path / "song"), str(song)],
                       cwd=tmp_path, capture_output=True, timeout=60)
    assert r.returncode == 0
    assert (tmp_path / "song.pdf").exists()
    assert not canary.exists()
