"""Studio features from issues #6 and #9: MP3 download, Technik data, playhead times."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from starlette.testclient import TestClient

from filmmusik.studio import server
from filmmusik.studio.server import download_disposition

BASE = "http://127.0.0.1:8765"
ROOT = Path(__file__).resolve().parents[1]


class FakeStudio:
    hub = None
    chat = None


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> TestClient:
    songs = tmp_path / "songs"
    songs.mkdir()
    (songs / "x.ly").write_text('\\header { title = "Frühstück: \\"Müsli\\"" }\n{ c\'1 }', encoding="utf-8")
    out = tmp_path / "out"
    (out / ".studio" / "x").mkdir(parents=True)
    (out / "x.mp3").write_bytes(b"ID3fake")
    (out / ".studio" / "x" / "engrave.json").write_text('{"ok": true, "log": "alles gut"}', encoding="utf-8")
    monkeypatch.setattr(server, "OUT", out)
    monkeypatch.setattr(server.library, "song_path", lambda name: songs / f"{name}.ly" if name == "x" else None)
    monkeypatch.setattr(server.library, "summary", lambda name: {"title": "Frühstück: \"Müsli\""})
    monkeypatch.setattr(server, "song_dir", lambda name: out / ".studio" / name)
    return TestClient(server.make_app(FakeStudio()), base_url=BASE)


def test_mp3_plays_inline_and_downloads_with_title(client: TestClient) -> None:
    assert "content-disposition" not in client.get("/api/songs/x/master.mp3").headers
    r = client.get("/api/songs/x/master.mp3?download=1")
    assert r.status_code == 200
    cd = r.headers["content-disposition"]
    assert cd.startswith("attachment;")
    assert 'filename="Fruehstueck Muesli.mp3"' in cd
    assert "filename*=UTF-8''Fr%C3%BChst%C3%BCck%20M%C3%BCsli.mp3" in cd


@pytest.mark.parametrize("title", ['a"b', "x\r\nSet-Cookie: y", "../../etc/passwd", "", "   "])
def test_download_name_is_safe(title: str) -> None:
    cd = download_disposition(title, "song")
    assert "\r" not in cd and "\n" not in cd and "/" not in cd.split("filename*")[0]
    name = re.search(r'filename="([^"]*)"', cd).group(1)
    assert name.endswith(".mp3") and len(name) > 4


def test_engrave_log_for_technik(client: TestClient) -> None:
    assert client.get("/api/songs/x/engrave").json()["log"] == "alles gut"
    assert client.get("/api/songs/nope/engrave").status_code == 404


@pytest.mark.parametrize("name", ["C059-Roman.otf", "C059-Bold.otf"])
def test_score_font_is_served(client: TestClient, name: str) -> None:
    r = client.get(f"/score-fonts/{name}")
    assert r.status_code == 200 and r.headers["content-type"] == "font/otf"


@pytest.mark.parametrize("name", ["emmentaler-20.otf", "..%2F..%2Fbin%2Flilypond", "C059-Roman.otf.bak"])
def test_only_score_fonts_are_served(client: TestClient, name: str) -> None:
    assert client.get(f"/score-fonts/{name}").status_code == 404


def test_preview_carries_note_times(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The playhead needs the time of every note head and the tempo map in quarters."""
    from filmmusik.studio import engrave

    monkeypatch.setattr(engrave, "STUDIO", tmp_path)
    song = tmp_path / "zeit.ly"
    song.write_text(
        '\\version "2.24.0"\n\\header { tagline = ##f }\n'
        "m = { \\tempo 4 = 120 c'4 d' e'2 | \\tempo 4 = 60 f'1 }\n"
        "\\score { \\new Staff \\m \\layout { } }\n\\score { \\m \\midi { } }\n",
        encoding="utf-8",
    )
    result = engrave.engrave(song)
    assert result["ok"], result["errors"]
    svg = (tmp_path / "zeit" / "score.svg").read_text(encoding="utf-8")
    starts = sorted({float(w) for w in re.findall(r'data-w="([^"]+)"', svg)})
    assert starts == [0.0, 0.25, 0.5, 1.0]
    assert 'class="ly-staff"' in svg and 'data-sys="0"' in svg
    import json

    tempos = json.loads((tmp_path / "zeit" / "notes.json").read_text(encoding="utf-8"))["tempos"]
    assert [(t["q"], t["bpm"]) for t in tempos] == [(0.0, 120.0), (4.0, 60.0)]
    assert result["version"] == engrave.PREVIEW_VERSION
