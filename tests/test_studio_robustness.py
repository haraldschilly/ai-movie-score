"""Review findings 6, 7 and 10 of PR #1: chip status, watcher survival, render lock."""

from __future__ import annotations

import asyncio
import os
import threading
import time
from pathlib import Path

import pytest

from filmmusik import render as render_mod
from filmmusik.render import SongError, song_lock
from filmmusik.studio import watch
from filmmusik.studio.chat import DENY_MARK, check_tool, chip_status

# --- 6: a chip is red only when our check refused the tool ------------------------------


def test_reason_carries_the_mark() -> None:
    assert check_tool("Read", {"file_path": "/etc/passwd"}).startswith(DENY_MARK)


@pytest.mark.parametrize(
    ("tool_id", "is_error", "text", "blocked", "expected"),
    [
        # reading docs/studio.md: the text says "nicht erlaubt", but the read worked
        ("t1", False, "Abgelehntes erscheint als roter Chip „nicht erlaubt“", set(), "ok"),
        ("t1", True, "uv run render: Fehler, nicht erlaubt", set(), "error"),
        ("t1", True, f"{DENY_MARK} Dieser Befehl ist im Studio nicht erlaubt.", set(), "blocked"),
        ("t1", True, "whatever the SDK says", {"t1"}, "blocked"),
        ("t2", False, "fertig", {"t1"}, "ok"),
    ],
)
def test_chip_status(tool_id: str, is_error: bool, text: str, blocked: set[str], expected: str) -> None:
    assert chip_status(tool_id, is_error, text, blocked) == expected


# --- 7: the preview worker survives a song that vanishes or breaks ---------------------


class FakeHub:
    def __init__(self) -> None:
        self.events: list[dict] = []

    def publish(self, event: dict) -> None:
        self.events.append(event)


def test_worker_survives_errors(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    song = tmp_path / "x.ly"
    song.write_text("{ c'1 }", encoding="utf-8")
    monkeypatch.setattr(watch.library, "song_path", lambda name: song)

    def engrave(path: Path) -> dict:
        calls.append(path)
        if len(calls) == 1:
            raise FileNotFoundError("weg")  # first song: engrave blows up
        return {"ok": True}

    def summary(name: str) -> dict:
        if name == "kaputt":
            raise FileNotFoundError("umbenannt")  # second song: summary blows up
        return {"name": name}

    calls: list[Path] = []
    monkeypatch.setattr(watch, "engrave", engrave)
    monkeypatch.setattr(watch.library, "summary", summary)

    async def go() -> list[dict]:
        hub = FakeHub()
        w = watch.Watcher(hub)
        task = asyncio.create_task(w.worker())
        for name in ("eins", "kaputt", "drei"):
            w.enqueue(name)
        for _ in range(100):
            if sum(e["type"] == "song_updated" for e in hub.events) == 3:
                break
            await asyncio.sleep(0.01)
        task.cancel()
        assert w.busy is None
        return hub.events

    updated = [e for e in asyncio.run(go()) if e["type"] == "song_updated"]
    assert [e["name"] for e in updated] == ["eins", "kaputt", "drei"]
    assert updated[0]["ok"] is False          # engrave error becomes a normal error result
    assert updated[1]["song"] is None         # summary error: no crash, just no summary
    assert updated[2]["song"] == {"name": "drei"}


def test_scan_errors_do_not_end_the_watcher(monkeypatch: pytest.MonkeyPatch) -> None:
    def boom() -> list:
        raise OSError("Laufwerk weg")

    async def go() -> None:
        w = watch.Watcher(FakeHub())
        monkeypatch.setattr(watch.library, "all_songs", boom)
        monkeypatch.setattr(watch, "INTERVAL", 0.01)
        task = asyncio.create_task(w.run())
        await asyncio.sleep(0.1)
        assert not task.done(), "run() darf nach einem Fehler nicht enden"
        task.cancel()

    asyncio.run(go())


# --- 10: one render per song at a time ---------------------------------------------------


@pytest.fixture
def out(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(render_mod, "OUT", tmp_path)
    return tmp_path


def test_second_render_waits(out: Path) -> None:
    order: list[str] = []

    def first() -> None:
        with song_lock("band"):
            order.append("erster an")
            time.sleep(0.6)
            order.append("erster fertig")

    t = threading.Thread(target=first)
    t.start()
    time.sleep(0.1)
    with song_lock("band"):
        order.append("zweiter an")
    t.join()
    assert order == ["erster an", "erster fertig", "zweiter an"]
    assert not (out / ".band.lock").exists()


def test_other_songs_do_not_wait(out: Path) -> None:
    with song_lock("band"):
        t0 = time.monotonic()
        with song_lock("messer"):
            pass
        assert time.monotonic() - t0 < 0.2


@pytest.mark.skipif(os.name == "nt", reason="on Windows only the age of a lock counts")
def test_lock_of_a_dead_process_is_taken_over(out: Path) -> None:
    (out / ".band.lock").write_text("999999999", encoding="ascii")  # no such process
    t0 = time.monotonic()
    with song_lock("band"):
        pass
    assert time.monotonic() - t0 < 0.2


def test_gives_up_after_waiting(out: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(render_mod, "LOCK_WAIT", 0.3)
    (out / ".band.lock").write_text(str(os.getpid()), encoding="ascii")  # alive: this test
    with pytest.raises(SongError, match="schon gerendert"):
        with song_lock("band"):
            pass


def test_lock_is_released_after_an_error(out: Path) -> None:
    with pytest.raises(RuntimeError):
        with song_lock("band"):
            raise RuntimeError("LilyPond kaputt")
    assert not (out / ".band.lock").exists()


# --- two studios / two previews of the same song at once ---------------------------------


def test_parallel_engraves_do_not_clash(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Both used to share `.tmp-<name>` and wipe each other's SVG ("LilyPond-Fehler in Zeile 0")."""
    from filmmusik.studio import engrave as engrave_mod
    from filmmusik.tools import SONGS

    monkeypatch.setattr(engrave_mod, "STUDIO", tmp_path)
    results: list[dict] = []
    threads = [threading.Thread(target=lambda: results.append(engrave_mod.engrave(SONGS / "band.ly")))
               for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert [r["ok"] for r in results] == [True, True], [r["errors"] for r in results]
    assert (tmp_path / "band" / "score.svg").exists()
    assert not list(tmp_path.glob(".tmp-*")), "Zwischenordner bleiben liegen"


def test_second_studio_opens_the_first(monkeypatch: pytest.MonkeyPatch) -> None:
    from filmmusik.studio import server

    opened: list[str] = []
    monkeypatch.setattr(server, "running_studio", lambda: "http://127.0.0.1:8765/")
    monkeypatch.setattr(server.webbrowser, "open", opened.append)
    monkeypatch.setattr(server, "serve", lambda *a: pytest.fail("zweites Studio gestartet"))
    monkeypatch.setattr("sys.argv", ["studio"])
    server.main()
    assert opened == ["http://127.0.0.1:8765/"]


def test_stopping_keeps_the_other_studios_entry(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import json

    from filmmusik.studio import server

    info = tmp_path / "server.json"
    monkeypatch.setattr(server, "SERVER_INFO", info)
    info.write_text(json.dumps({"url": "http://127.0.0.1:8765/", "pid": os.getpid() + 1}), encoding="utf-8")
    server.forget_server_info()
    assert info.exists()
    info.write_text(json.dumps({"url": "http://127.0.0.1:8766/", "pid": os.getpid()}), encoding="utf-8")
    server.forget_server_info()
    assert not info.exists()
