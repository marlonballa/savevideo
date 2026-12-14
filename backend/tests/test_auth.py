from fastapi import Depends
from fastapi.testclient import TestClient

from app.auth import issue_token, require_auth, verify_token
from app.main import create_app
from tests.conftest import make_settings


def make_client(tmp_path, **overrides):
    app = create_app(make_settings(tmp_path, **overrides))

    @app.get("/protected", dependencies=[Depends(require_auth)])
    def protected():
        return {"ok": True}

    return TestClient(app)


def test_login_with_right_password_returns_valid_token(tmp_path):
    client = make_client(tmp_path)
    response = client.post("/api/login", json={"password": "senha-teste"})
    assert response.status_code == 200
    token = response.json()["token"]
    assert verify_token("segredo-teste", token, max_age=60)
    assert client.get("/protected", headers={"Authorization": f"Bearer {token}"}).status_code == 200


def test_login_with_wrong_password_is_401(tmp_path):
    client = make_client(tmp_path)
    assert client.post("/api/login", json={"password": "errada"}).status_code == 401


def test_sixth_attempt_after_five_failures_is_429(tmp_path):
    client = make_client(tmp_path)
    for _ in range(5):
        assert client.post("/api/login", json={"password": "errada"}).status_code == 401
    assert client.post("/api/login", json={"password": "senha-teste"}).status_code == 429


def test_success_resets_failure_counter(tmp_path):
    client = make_client(tmp_path)
    for _ in range(4):
        client.post("/api/login", json={"password": "errada"})
    assert client.post("/api/login", json={"password": "senha-teste"}).status_code == 200
    for _ in range(5):
        assert client.post("/api/login", json={"password": "errada"}).status_code == 401


def test_expired_token_fails_verification():
    token = issue_token("segredo")
    assert verify_token("segredo", token, max_age=60)
    assert not verify_token("segredo", token, max_age=-1)
    assert not verify_token("outro-segredo", token, max_age=60)


def test_protected_route_without_or_with_bad_token_is_401(tmp_path):
    client = make_client(tmp_path)
    assert client.get("/protected").status_code == 401
    assert client.get("/protected", headers={"Authorization": "Bearer lixo"}).status_code == 401
