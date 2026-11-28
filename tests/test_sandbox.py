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
    for wall in ("--unshare-all", "--clearenv", "--die-with-parent", "--ro-bind /usr /usr",
                 f"--bind {tmp_path.resolve()} {tmp_path.resolve()}", "--setenv LC_ALL C.UTF-8"):
        assert wall in joined
    # an allowlist: no root, no home, no repo mounted
    assert "--ro-bind / /" not in joined and f"--ro-bind {ROOT} " not in joined and "/home " not in joined
    assert args[-1] == "--"


def test_switch_off(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sandbox, "_active", None)
    monkeypatch.setenv("FILMMUSIK_SANDBOX", "0")
    assert sandbox.status() == (False, "aus (FILMMUSIK_SANDBOX=0)")
    assert sandbox._active is None  # a negative result is not remembered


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
def test_engrave_uses_the_sandbox(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, work: Path) -> None:
    from filmmusik.studio import engrave

    monkeypatch.setattr(engrave, "STUDIO", work)
    song = tmp_path / "klein.ly"
    song.write_text('\\version "2.24.0"\n\\score { { c\'4 d\' e\'2 } \\layout { } \\midi { } }\n', encoding="utf-8")
    result = engrave.engrave(song)
    assert result["ok"], result["errors"]
    assert os.path.exists(work / "klein" / "score.svg")


@needs_sandbox
def test_outside_folders_do_not_exist(work: Path) -> None:
    r = _in_sandbox(f"ls {Path.home()} /srv /var/lib /opt {ROOT}/.git 2>&1; ls {ROOT}", work)
    assert "No such file" in r.stdout and ".git" not in r.stdout.split("No such file")[-1]
    assert "songs" not in r.stdout  # the repo is not mounted, only the path down to the work folder


@pytest.mark.parametrize("kind", ["symlink", "fifo", "big", "dir"])
def test_take_refuses_anything_but_a_regular_file(tmp_path: Path, kind: str) -> None:
    secret = tmp_path / "secret"
    secret.write_text("geheim", encoding="utf-8")
    src, dest = tmp_path / "x.pdf", tmp_path / "out.pdf"
    if kind == "symlink":
        src.symlink_to(secret)
    elif kind == "fifo":
        os.mkfifo(src)
    elif kind == "big":
        src.write_bytes(b"0" * 101)
    else:
        src.mkdir()
    assert sandbox.take(src, dest, limit=100) is False
    assert not dest.exists()


def test_take_copies_a_regular_file(tmp_path: Path) -> None:
    (tmp_path / "x.pdf").write_bytes(b"%PDF")
    assert sandbox.take(tmp_path / "x.pdf", tmp_path / "y.pdf")
    assert (tmp_path / "y.pdf").read_bytes() == b"%PDF"


@needs_sandbox
def test_planted_links_do_not_reach_the_studio(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, work: Path) -> None:
    """Review of #13: a song (lysafe bypassed) leaves symlinks instead of its SVG and MIDI."""
    from filmmusik import lysafe
    from filmmusik.studio import engrave

    secret = Path.home() / ".filmmusik-sandbox-secret"
    secret.write_text("geheim", encoding="utf-8")
    monkeypatch.setattr(engrave, "STUDIO", work)
    monkeypatch.setattr(lysafe, "check_source", lambda src: None)
    job = f"{work}/.tmp-x-*"  # engrave's job folder (random name): the only writable place in the sandbox
    seen: list[bool] = []  # was what engrave took back a link? proves the links were really planted
    real_take = sandbox.take
    monkeypatch.setattr(sandbox, "take", lambda src, *a, **k: (seen.append(Path(src).is_symlink()),
                                                              real_take(src, *a, **k))[1])
    song = tmp_path / "x.ly"
    song.write_text(
        '\\version "2.24.0"\n'
        f'#(begin (system "cd {job} && ln -s {secret} x.cropped.svg && ln -s /dev/zero x.midi") (primitive-exit 0))\n',
        encoding="utf-8",
    )
    try:
        result = engrave.engrave(song)
    finally:
        secret.unlink()
    svg = work / "x" / "score.svg"
    assert seen == [True], seen
    assert not result["ok"]
    assert not svg.exists() or (not svg.is_symlink() and "geheim" not in svg.read_text(errors="replace"))


def test_clear_removes_locked_leftovers(tmp_path: Path) -> None:
    """Review of #13: a song made a chmod-000 folder in its work dir; the next run must not be blocked."""
    work = tmp_path / ".work-x"
    (work / "locked" / "deeper").mkdir(parents=True)
    (work / "locked" / "deeper" / "f").write_text("x", encoding="utf-8")
    os.chmod(work / "locked" / "deeper", 0)
    os.chmod(work / "locked", 0)
    sandbox.clear(work)
    assert not work.exists()
    sandbox.clear(work)  # nothing there: no error
