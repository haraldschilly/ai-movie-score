"""LilyPond sandbox (sandbox.py, Linux + bubblewrap).

The first tests run everywhere. The ones marked `needs_sandbox` run only where bubblewrap
really works (CI installs it); they prove the walls with real processes and a real song that
lysafe would refuse but that is fed to LilyPond directly here.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

from filmmusik import sandbox
from filmmusik.tools import OUT, ROOT, lilypond_exe

ACTIVE = sandbox.status()[0]
needs_sandbox = pytest.mark.skipif(not ACTIVE, reason=f"keine Sandbox hier: {sandbox.status()[1]}")


@pytest.mark.skipif(not os.environ.get("FILMMUSIK_REQUIRE_SANDBOX"), reason="nur in CI verlangt")
def test_sandbox_is_there_when_required() -> None:
    """CI installs bubblewrap and sets FILMMUSIK_REQUIRE_SANDBOX=1, so the tests below never skip there."""
    assert ACTIVE, sandbox.status()[1]


def test_without_sandbox_argv_is_unchanged(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(sandbox, "status", lambda: (False, "aus"))
    assert sandbox.wrap(["lilypond", Path("x.ly")], writable=tmp_path) == ["lilypond", "x.ly"]


def test_walls_in_the_command_line(tmp_path: Path) -> None:
    args = sandbox._base("/usr/bin/bwrap", tmp_path)
    joined = " ".join(args)
    for wall in ("--unshare-all", "--clearenv", "--die-with-parent", "--tmpfs /home", "--tmpfs /run",
                 "--ro-bind / /", f"--ro-bind {ROOT} {ROOT}", f"--bind {tmp_path.resolve()} {tmp_path.resolve()}"):
        assert wall in joined
    # order matters: the writable folder is mounted after (= on top of) the read-only repo
    assert joined.index(f"--ro-bind {ROOT} ") < joined.index(f"--bind {tmp_path.resolve()} ")
    assert args[-1] == "--"


def test_switch_off(monkeypatch: pytest.MonkeyPatch) -> None:
    sandbox.status.cache_clear()
    monkeypatch.setenv("FILMMUSIK_SANDBOX", "0")
    try:
        assert sandbox.status() == (False, "aus (FILMMUSIK_SANDBOX=0)")
    finally:
        monkeypatch.delenv("FILMMUSIK_SANDBOX")
        sandbox.status.cache_clear()


def _in_sandbox(script: str, writable: Path) -> subprocess.CompletedProcess:
    return subprocess.run(sandbox.wrap(["/bin/sh", "-c", script], writable=writable),
                          capture_output=True, text=True, timeout=60, check=False)


@pytest.fixture
def work() -> Path:
    d = OUT / ".sandbox-test"
    d.mkdir(parents=True, exist_ok=True)
    yield d
    subprocess.run(["rm", "-rf", str(d)], check=False)


@needs_sandbox
def test_home_is_hidden(work: Path) -> None:
    secret = Path.home() / ".filmmusik-sandbox-probe"
    secret.write_text("geheim", encoding="utf-8")
    try:
        r = _in_sandbox(f"cat {secret}", work)
        assert r.returncode != 0 and "geheim" not in r.stdout
    finally:
        secret.unlink()


@needs_sandbox
def test_only_the_work_folder_is_writable(work: Path) -> None:
    r = _in_sandbox(f"touch {work}/ok && touch {ROOT}/songs/nope.ly; echo done", work)
    assert (work / "ok").exists()
    assert not (ROOT / "songs" / "nope.ly").exists()
    assert "done" in r.stdout


@needs_sandbox
def test_no_network_and_no_environment(work: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test-secret")
    # /proc/net/dev lists the interfaces of this network namespace (/sys would show the host's)
    r = _in_sandbox("tail -n +3 /proc/net/dev | cut -d: -f1; echo ---; env", work)
    interfaces = r.stdout.split("---")[0].split()
    assert interfaces == ["lo"], r.stdout
    assert "sk-test-secret" not in r.stdout


@needs_sandbox
def test_lilypond_runs_inside_and_scheme_cannot_get_out(work: Path) -> None:
    """A song with Scheme code (lysafe would refuse it; here it goes to LilyPond directly):
    inside the sandbox it may run, but cannot touch the home folder or the repo."""
    target = Path.home() / ".filmmusik-pwned"
    song = work / "boese.ly"
    song.write_text(
        '\\version "2.24.0"\n'
        f'#(system "touch {target} {ROOT}/songs/pwned.ly; touch {work}/inside")\n'
        "{ c'1 }\n",
        encoding="utf-8",
    )
    r = subprocess.run(sandbox.wrap([lilypond_exe(), "--loglevel=ERROR", "-o", str(work / "boese"), str(song)],
                                    writable=work), capture_output=True, text=True, timeout=120, check=False)
    assert r.returncode == 0, r.stderr
    assert (work / "boese.pdf").exists()               # LilyPond works in the sandbox
    assert (work / "inside").exists()                  # the code did run …
    assert not target.exists()                         # … but could not leave
    assert not (ROOT / "songs" / "pwned.ly").exists()


@needs_sandbox
def test_engrave_uses_the_sandbox(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from filmmusik.studio import engrave

    monkeypatch.setattr(engrave, "STUDIO", OUT / ".sandbox-test")
    song = tmp_path / "klein.ly"
    song.write_text('\\version "2.24.0"\n\\score { { c\'4 d\' e\'2 } \\layout { } \\midi { } }\n', encoding="utf-8")
    result = engrave.engrave(song)
    assert result["ok"], result["errors"]
    assert os.path.exists(OUT / ".sandbox-test" / "klein" / "score.svg")
