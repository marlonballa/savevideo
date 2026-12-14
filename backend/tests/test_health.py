from fastapi.testclient import TestClient

from app.main import create_app
from tests.conftest import make_settings


def test_health_reports_ok_and_ytdlp_version(tmp_path):
    client = TestClient(create_app(make_settings(tmp_path)))
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert isinstance(body["ytdlp_version"], str) and body["ytdlp_version"]
