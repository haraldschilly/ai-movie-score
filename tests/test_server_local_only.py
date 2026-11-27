"""The studio server talks only to its own tab on this machine (LocalOnly in server.py)."""

from __future__ import annotations

import pytest
from starlette.applications import Starlette
from starlette.responses import PlainTextResponse
from starlette.routing import Route, WebSocketRoute
from starlette.testclient import TestClient
from starlette.websockets import WebSocket, WebSocketDisconnect

from filmmusik.studio.server import LocalOnly

BASE = "http://127.0.0.1:8765"
HOST = {"host": "127.0.0.1:8765"}  # the WebSocket test client sends "testserver" otherwise
OWN = {**HOST, "origin": BASE}


async def hello(request) -> PlainTextResponse:
    return PlainTextResponse("ok")


async def ws(websocket: WebSocket) -> None:
    await websocket.accept()
    await websocket.send_text("hi")
    await websocket.close()


@pytest.fixture
def client() -> TestClient:
    app = Starlette(routes=[Route("/x", hello, methods=["GET", "POST"]), WebSocketRoute("/ws", ws)])
    return TestClient(LocalOnly(app), base_url=BASE)


def test_own_tab_works(client: TestClient) -> None:
    assert client.get("/x").status_code == 200
    assert client.post("/x", headers=OWN).status_code == 200
    with client.websocket_connect("/ws", headers=OWN) as s:
        assert s.receive_text() == "hi"


def test_localhost_name_works(client: TestClient) -> None:
    h = {"host": "localhost:8765", "origin": "http://localhost:8765"}
    assert client.post("/x", headers=h).status_code == 200


@pytest.mark.parametrize("origin", ["https://evil.example", "null", "http://127.0.0.1:9999",
                                    "http://localhost:8765"])  # localhost ≠ 127.0.0.1 here
def test_foreign_origin_is_refused(client: TestClient, origin: str) -> None:
    assert client.post("/x", headers={"origin": origin}).status_code == 403
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/ws", headers={**HOST, "origin": origin}) as s:
            s.receive_text()


@pytest.mark.parametrize("host", ["evil.example:8765", "evil.example", "192.168.1.5:8765"])
def test_foreign_host_is_refused(client: TestClient, host: str) -> None:
    """DNS rebinding: evil.example resolves to 127.0.0.1, but the Host header gives it away."""
    assert client.get("/x", headers={"host": host}).status_code == 403


def test_preview_files_are_served_inert(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    """Opened directly, a preview SVG must not run script with the studio's origin."""
    from filmmusik.studio import server

    (tmp_path / "x").mkdir()
    (tmp_path / "x" / "score.svg").write_text("<svg xmlns='http://www.w3.org/2000/svg'/>", encoding="utf-8")
    monkeypatch.setattr(server, "song_dir", lambda name: tmp_path / name)
    monkeypatch.setattr(server.library, "song_path", lambda name: tmp_path / f"{name}.ly")

    class FakeStudio:
        hub = None
        chat = None

    app = server.make_app(FakeStudio())
    r = TestClient(app, base_url=BASE).get("/api/songs/x/score.svg")
    assert r.status_code == 200
    assert r.headers["content-security-policy"].startswith("sandbox")
    assert r.headers["x-content-type-options"] == "nosniff"
