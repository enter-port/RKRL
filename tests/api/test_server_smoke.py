import pytest
from fastapi.testclient import TestClient
from api.server import app


def test_root_returns_metadata():
    client = TestClient(app)
    r = client.get("/")
    assert r.status_code == 200
    data = r.json()
    assert data["name"] == "RKRL Battle API"
    assert "version" in data


def test_health_check():
    client = TestClient(app)
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}
