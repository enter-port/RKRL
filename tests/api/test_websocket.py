import pytest
from fastapi.testclient import TestClient
from api.server import app
from api.battle_registry import reset_registry


@pytest.fixture
def client():
    reset_registry()
    yield TestClient(app)
    reset_registry()


def test_ws_connect_and_receive_initial_state(client):
    create = client.post("/api/battle/create", json={
        "side0_sprite_ids": ["spr_ignis"] * 6,
        "side1_sprite_ids": ["spr_draco"] * 6,
        "seed": 42,
        "side1_policy": "random",
    }).json()
    bid = create["battle_id"]

    with client.websocket_connect(f"/api/battle/{bid}/stream?side=p1") as ws:
        msg1 = ws.receive_json()
        assert msg1["type"] == "state"
        assert msg1["turn"] == 0
        msg2 = ws.receive_json()
        assert msg2["type"] == "action_request"
        assert msg2["side"] == "p1"


def test_ws_submit_action(client):
    create = client.post("/api/battle/create", json={
        "side0_sprite_ids": ["spr_ignis"] * 6,
        "side1_sprite_ids": ["spr_draco"] * 6,
        "seed": 42,
        "side1_policy": "random",
    }).json()
    bid = create["battle_id"]

    with client.websocket_connect(f"/api/battle/{bid}/stream?side=p1") as ws:
        ws.receive_json()  # state
        ws.receive_json()  # action_request

        # 提交一个合法动作（聚能 index）
        ws.send_json({"type": "action", "action": {"kind": "skill", "index": 5}})

        # 收到新 state
        msg = ws.receive_json()
        assert msg["type"] in ("state", "event")
