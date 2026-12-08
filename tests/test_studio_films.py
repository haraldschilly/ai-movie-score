"""Films in the studio: IDs like `nachtwald/01-vorspann`, URLs with `~`, flat preview folders,
masters in output/<film>/, film headers from film.md."""

from __future__ import annotations

from pathlib import Path

import pytest
from starlette.testclient import TestClient

from filmmusik import tools
from filmmusik.studio import engrave, library, server, watch

BASE = "http://127.0.0.1:8765"
REAL_ROOT = tools.ROOT  # LilyPond runs with cwd = the real repo
SONG = '\\version "2.24.0"\n\\header {{ title = "{t}" tagline = ##f }}\n{{ c\'1 }}\n'


class FakeHub:
    def __init__(self) -> None:
        self.events: list[dict] = []

    def publish(self, event: dict) -> None:
        self.events.append(event)


class FakeStudio:
    hub = None
    chat = None


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    songs = tmp_path / "songs"
    out = tmp_path / "output"
    for sid, title in (("band", "Band"), ("nachtwald/01-vorspann", "Vorspann"), ("piraten/01-vorspann", "Hafen")):
        (songs / f"{sid}.ly").parent.mkdir(parents=True, exist_ok=True)
        (songs / f"{sid}.ly").write_text(SONG.format(t=title), encoding="utf-8")
    (songs / "nachtwald" / "film.md").write_text("# Die Nacht im Wald\n\nZwei Freunde.\n", encoding="utf-8")
    (out / "nachtwald").mkdir(parents=True)
    (out / "nachtwald" / "01-vorspann.mp3").write_bytes(b"ID3nacht")
    (out / "band.mp3").write_bytes(b"ID3band")
    monkeypatch.setattr(tools, "ROOT", tmp_path)
    monkeypatch.setattr(tools, "SONGS", songs)
    monkeypatch.setattr(tools, "OUT", out)
    for mod in (library, server, watch):
        monkeypatch.setattr(mod, "OUT", out)
    monkeypatch.setattr(engrave, "STUDIO", out / ".studio")
    return tmp_path


@pytest.fixture
def client(repo: Path) -> TestClient:
    return TestClient(server.make_app(FakeStudio()), base_url=BASE)


def test_song_list_has_ids_and_films(repo: Path) -> None:
    songs = {s["name"]: s for s in library.song_list()}
    assert list(songs) == ["band", "nachtwald/01-vorspann", "piraten/01-vorspann"]
    s = songs["nachtwald/01-vorspann"]
    assert (s["film"], s["stem"], s["title"], s["file"]) == ("nachtwald", "01-vorspann", "Vorspann",
                                                             "songs/nachtwald/01-vorspann.ly")
    assert s["master"]["exists"] and s["master"]["file"] == "output/nachtwald/01-vorspann.mp3"
    assert s["master"]["folder"] == str(repo / "output" / "nachtwald")
    assert songs["band"]["film"] is None
    assert not songs["piraten/01-vorspann"]["master"]["exists"]  # same name, other film
    films = {f["name"]: f for f in library.films()}
    assert films["nachtwald"]["title"] == "Die Nacht im Wald" and films["piraten"]["notes"] is False


def test_urls_carry_the_film_with_a_tilde(client: TestClient) -> None:
    r = client.get("/api/songs/nachtwald~01-vorspann")
    assert r.status_code == 200
    assert r.json()["name"] == "nachtwald/01-vorspann" and "Vorspann" in r.json()["source"]
    assert client.get("/api/songs/nachtwald~01-vorspann/master.mp3").content == b"ID3nacht"
    assert client.get("/api/songs/band/master.mp3").content == b"ID3band"
    assert client.get("/api/songs/piraten~01-vorspann/master.mp3").status_code == 404  # not rendered yet
    films = client.get("/api/films").json()
    assert [f["name"] for f in films] == ["nachtwald", "piraten"]


def test_download_name_of_a_film_song(client: TestClient) -> None:
    cd = client.get("/api/songs/nachtwald~01-vorspann/master.mp3?download=1").headers["content-disposition"]
    assert 'filename="Vorspann.mp3"' in cd


@pytest.mark.parametrize("url", [
    "/api/songs/nachtwald~gibtsnicht", "/api/songs/a~b~c", "/api/songs/~band", "/api/songs/nachtwald~",
    "/api/songs/..~band", "/api/songs/nachtwald%2F01-vorspann", "/api/songs/nachtwald/01-vorspann",
    "/api/songs/Nachtwald~01-vorspann", "/api/songs/nachtwald~..%2F..%2Fband",
])
def test_bad_song_urls(client: TestClient, url: str) -> None:
    assert client.get(url).status_code == 404


def test_save_a_film_song_from_the_editor(client: TestClient, repo: Path) -> None:
    path = repo / "songs" / "nachtwald" / "01-vorspann.ly"
    r = client.put("/api/songs/nachtwald~01-vorspann", json={"source": "{ d'1 }", "mtime": path.stat().st_mtime})
    assert r.status_code == 200
    assert path.read_text(encoding="utf-8") == "{ d'1 }"
    assert not list((repo / "songs" / "nachtwald").glob(".*.part"))


def test_preview_folders_are_flat_and_separate(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(tools, "ROOT", REAL_ROOT)  # absolute paths for LilyPond, which runs in the repo
    for sid in ("nachtwald/01-vorspann", "piraten/01-vorspann"):
        result = engrave.engrave(repo / "songs" / f"{sid}.ly")
        assert result["ok"], result["errors"]
        assert result["name"] == sid
    studio = repo / "output" / ".studio"
    assert (studio / "nachtwald~01-vorspann" / "score.svg").exists()
    assert (studio / "piraten~01-vorspann" / "score.svg").exists()
    assert not engrave.needs_engrave(repo / "songs" / "nachtwald" / "01-vorspann.ly")
    assert library.summary("nachtwald/01-vorspann")["engrave"]["ok"] is True


def test_watcher_knows_films_and_their_masters(repo: Path) -> None:
    (repo / "output" / ".studio").mkdir(exist_ok=True)
    (repo / "output" / ".studio" / "fremd.mp3").write_bytes(b"x")  # not a film folder
    assert watch.masters() == {"band": repo / "output" / "band.mp3",
                               "nachtwald/01-vorspann": repo / "output" / "nachtwald" / "01-vorspann.mp3"}
    hub = FakeHub()
    w = watch.Watcher(hub)
    w.scan()
    names = [e["name"] for e in hub.events if e["type"] == "song_added"]
    assert names == ["band", "nachtwald/01-vorspann", "piraten/01-vorspann"]
    assert [e for e in hub.events if e["type"] == "films_changed"][0]["films"][0]["title"] == "Die Nacht im Wald"
    hub.events.clear()
    w.scan()
    assert not [e for e in hub.events if e["type"] in ("films_changed", "song_added")]
    # a new film with film.md, and a master for the second film
    (repo / "songs" / "weltraum").mkdir()
    (repo / "songs" / "weltraum" / "film.md").write_text("# Im All\n", encoding="utf-8")
    (repo / "output" / "piraten").mkdir()
    (repo / "output" / "piraten" / "01-vorspann.mp3").write_bytes(b"ID3")
    w.scan()
    changed = [e for e in hub.events if e["type"] == "films_changed"]
    assert changed and [f["title"] for f in changed[0]["films"]] == ["Die Nacht im Wald", "piraten", "Im All"]
    assert [e["name"] for e in hub.events if e["type"] == "master_updated"] == ["piraten/01-vorspann"]


# --- "+ Neuer Film": POST /api/films ----------------------------------------------------

OWN = {"origin": BASE}


def test_new_film_from_the_dialog(client: TestClient, repo: Path) -> None:
    r = client.post("/api/films", headers=OWN,
                    json={"title": "Im All", "about": "Ein Roboter sucht seinen Hund.", "moods": ["spannend"]})
    assert r.status_code == 201
    assert r.json()["film"] == {"name": "im-all", "title": "Im All", "notes": True,
                                "summary": "Ein Roboter sucht seinen Hund."}
    assert [f["name"] for f in r.json()["films"]] == ["im-all", "nachtwald", "piraten"]
    text = (repo / "songs" / "im-all" / "film.md").read_text(encoding="utf-8")
    assert text.startswith("# Im All\n") and "- Grundstimmung: spannend\n" in text
    assert client.get("/api/films").json() == r.json()["films"]


def test_new_film_with_nothing_filled_in(client: TestClient, repo: Path) -> None:
    for body, title in (({}, "Film 1"), ({"title": "  ", "about": "", "moods": []}, "Film 2")):
        r = client.post("/api/films", headers=OWN, json=body)
        assert r.status_code == 201
        assert r.json()["film"]["title"] == title
    assert (repo / "songs" / "film-1" / "film.md").exists() and (repo / "songs" / "film-2" / "film.md").exists()


def test_new_film_same_title_and_odd_input(client: TestClient, repo: Path) -> None:
    r = client.post("/api/films", headers=OWN, json={"title": "Nachtwald\nzwei", "moods": ["<script>", "gruselig"]})
    assert r.json()["film"]["name"] == "nachtwald-zwei" and r.json()["film"]["title"] == "Nachtwald zwei"
    assert client.post("/api/films", headers=OWN, json={"title": "Nachtwald"}).json()["film"]["name"] == "nachtwald-2"
    assert client.post("/api/films", headers=OWN, json={"title": "Band"}).json()["film"]["name"] == "band-2"
    text = (repo / "songs" / "nachtwald-zwei" / "film.md").read_text(encoding="utf-8")
    assert "- Grundstimmung: gruselig\n" in text and "script" not in text
    assert (repo / "songs" / "nachtwald" / "film.md").read_text(encoding="utf-8").startswith("# Die Nacht im Wald")


def test_new_film_refuses_a_broken_request(client: TestClient, repo: Path) -> None:
    r = client.post("/api/films", headers={**OWN, "content-type": "application/json"}, content=b"[1, 2]")
    assert r.status_code == 400 and r.json()["error"]
    r = client.post("/api/films", headers={**OWN, "content-type": "application/json"}, content=b"kein json")
    assert r.status_code == 400
    assert [f["name"] for f in client.get("/api/films").json()] == ["nachtwald", "piraten"]


def test_new_film_only_from_the_studio_tab(client: TestClient, repo: Path) -> None:
    r = client.post("/api/films", headers={"origin": "https://evil.example"}, json={"title": "Böse"})
    assert r.status_code == 403
    assert not (repo / "songs" / "boese").exists()
