import pytest
from fastapi.testclient import TestClient

from app import routes_media
from app.downloader import DownloadError, LimitExceeded, VideoInfo
from app.main import create_app
from tests.conftest import make_settings

INFO = VideoInfo("Treino", "https://img/x.jpg", 42, "Instagram", "conta")


@pytest.fixture
def setup(tmp_path, monkeypatch):
    monkeypatch.setattr(routes_media, "validate_public_url", lambda url: url)
    monkeypatch.setattr(routes_media, "fetch_info", lambda url, settings: INFO)

    def fake_download(url, fmt, workdir, settings):
        path = workdir / f"abc.{fmt}"
        path.write_bytes(b"conteudo-do-video")
        return path

    monkeypatch.setattr(routes_media, "download_media", fake_download)

    def build(**overrides):
        app = create_app(make_settings(tmp_path / "tmp", **overrides))
        client = TestClient(app)
        token = client.post("/api/login", json={"password": "senha-teste"}).json()["token"]
        client.headers["Authorization"] = f"Bearer {token}"
        return app, client

    return build


def leftovers(app):
    return [p for p in app.state.settings.tmp_dir.rglob("*") if p.is_file()]


def test_info_and_download_require_token(setup):
    app, client = setup()
    anon = TestClient(app)
    assert anon.post("/api/info", json={"url": "https://x/y"}).status_code == 401
    assert anon.post("/api/download", json={"url": "https://x/y", "format": "mp4"}).status_code == 401


def test_rejected_url_is_400_with_message(setup, monkeypatch):
    app, client = setup()
    monkeypatch.undo()
    response = client.post("/api/info", json={"url": "http://127.0.0.1/x"})
    assert response.status_code == 400
    assert response.json()["detail"]


def test_info_returns_metadata(setup):
    _, client = setup()
    body = client.post("/api/info", json={"url": "https://x/y"}).json()
    assert body == {
        "title": "Treino",
        "thumbnail": "https://img/x.jpg",
        "duration_seconds": 42,
        "platform": "Instagram",
        "uploader": "conta",
    }


def test_limit_exceeded_is_413(setup, monkeypatch):
    app, client = setup()

    def boom(url, fmt, workdir, settings):
        (workdir / "parcial.mp4").write_bytes(b"x")
        raise LimitExceeded("Esse vídeo é longo demais (limite de 30 minutos).")

    monkeypatch.setattr(routes_media, "download_media", boom)
    response = client.post("/api/download", json={"url": "https://x/y", "format": "mp4"})
    assert response.status_code == 413
    assert "30 minutos" in response.json()["detail"]
    assert leftovers(app) == []


def test_download_error_is_502_without_internal_details_and_cleans_up(setup, monkeypatch):
    app, client = setup()

    def boom(url, fmt, workdir, settings):
        (workdir / "parcial.mp4").write_bytes(b"x")
        raise DownloadError("Esse vídeo é privado ou exige login.")

    monkeypatch.setattr(routes_media, "download_media", boom)
    response = client.post("/api/download", json={"url": "https://x/y", "format": "mp4"})
    assert response.status_code == 502
    assert response.json()["detail"] == "Esse vídeo é privado ou exige login."
    assert leftovers(app) == []


def test_unexpected_error_is_generic_502_and_cleans_up(setup, monkeypatch):
    app, client = setup()

    def boom(url, fmt, workdir, settings):
        (workdir / "parcial.mp4").write_bytes(b"x")
        raise RuntimeError("detalhe interno secreto")

    monkeypatch.setattr(routes_media, "download_media", boom)
    response = client.post("/api/download", json={"url": "https://x/y", "format": "mp4"})
    assert response.status_code == 502
    assert "secreto" not in response.text
    assert leftovers(app) == []


def test_download_flow_delivers_file_once_and_deletes_it(setup):
    app, client = setup()
    response = client.post("/api/download", json={"url": "https://x/y", "format": "mp4"})
    assert response.status_code == 200
    url = response.json()["download_url"]
    assert url.startswith("/api/file/")
    anon = TestClient(app)
    file_response = anon.get(url)
    assert file_response.status_code == 200
    assert file_response.content == b"conteudo-do-video"
    assert "abc.mp4" in file_response.headers["content-disposition"]
    assert leftovers(app) == []
    assert anon.get(url).status_code == 404


def test_expired_ticket_is_404(setup):
    app, client = setup(ticket_ttl_seconds=-1)
    url = client.post("/api/download", json={"url": "https://x/y", "format": "mp3"}).json()["download_url"]
    assert TestClient(app).get(url).status_code == 404


def test_download_slots_exhausted_is_429(setup):
    app, client = setup(max_concurrent=1)
    assert app.state.download_slots.acquire(blocking=False)
    response = client.post("/api/download", json={"url": "https://x/y", "format": "mp4"})
    assert response.status_code == 429
    assert "Muitos downloads" in response.json()["detail"]
