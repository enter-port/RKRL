import pytest
from fastapi.testclient import TestClient
from api.server import app
from api.battle_registry import reset_registry


@pytest.fixture
def client():
    reset_registry()
    yield TestClient(app)
    reset_registry()


def test_create_battle_endpoint(client):
    r = client.post("/api/battle/create", json={
        "side0_sprite_ids": ["spr_ignis"] * 6,
        "side1_sprite_ids": ["spr_draco"] * 6,
        "seed": 42,
    })
    assert r.status_code == 200
    data = r.json()
    assert "battle_id" in data
    assert data["config"]["seed"] == 42


def test_get_battle_state(client):
    create = client.post("/api/battle/create", json={
        "side0_sprite_ids": ["spr_ignis"] * 6,
        "side1_sprite_ids": ["spr_draco"] * 6,
        "seed": 42,
    }).json()
    bid = create["battle_id"]
    r = client.get(f"/api/battle/{bid}")
    assert r.status_code == 200
    state = r.json()
    assert state["battle_id"] == bid
    assert state["turn"] == 0


def test_submit_action_rest(client):
    create = client.post("/api/battle/create", json={
        "side0_sprite_ids": ["spr_ignis"] * 6,
        "side1_sprite_ids": ["spr_draco"] * 6,
        "seed": 42,
        "side1_policy": "random",
    }).json()
    bid = create["battle_id"]
    r = client.post(f"/api/battle/{bid}/action", json={"kind": "skill", "index": 3})
    assert r.status_code == 200
    data = r.json()
    assert data["resolved"] is True


def test_data_sprites_list(client):
    r = client.get("/api/data/sprites")
    assert r.status_code == 200
    sprites = r.json()
    assert "spr_ignis" in sprites
