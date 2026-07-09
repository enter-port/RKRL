"""E2E：完整对战流程（REST + WS）。"""
import pytest
from fastapi.testclient import TestClient
from api.server import app
from api.battle_registry import reset_registry


@pytest.fixture
def client():
    reset_registry()
    yield TestClient(app)
    reset_registry()


def test_full_battle_via_rest(client):
    """通过 REST 跑完整对战。"""
    create = client.post("/api/battle/create", json={
        "side0_sprite_ids": ["spr_ignis"] * 6,
        "side1_sprite_ids": ["spr_draco"] * 6,
        "seed": 42,
        "side1_policy": "random",
    }).json()
    bid = create["battle_id"]

    for turn in range(60):
        state = client.get(f"/api/battle/{bid}").json()
        if state["ended"]:
            break
        # 总是用 gather_idx = 5（learnable_skills 通常是 4-5 个，聚能在末尾）
        # spr_ignis.learnable_skills = 5 个，所以聚能 idx = 5
        r = client.post(f"/api/battle/{bid}/action", json={"kind": "skill", "index": 5})
        if r.status_code != 200:
            # 尝试 index=0
            client.post(f"/api/battle/{bid}/action", json={"kind": "skill", "index": 0})

    final = client.get(f"/api/battle/{bid}").json()
    assert final["ended"] is True


def test_full_battle_via_ws(client):
    """通过 WebSocket 跑完整对战。"""
    create = client.post("/api/battle/create", json={
        "side0_sprite_ids": ["spr_ignis"] * 6,
        "side1_sprite_ids": ["spr_draco"] * 6,
        "seed": 42,
        "side1_policy": "random",
    }).json()
    bid = create["battle_id"]

    with client.websocket_connect(f"/api/battle/{bid}/stream?side=p1") as ws:
        ws.receive_json()  # state
        action_req = ws.receive_json()
        assert action_req["type"] == "action_request"

        for turn in range(60):
            if action_req.get("type") != "action_request":
                break
            legal = action_req.get("legal_actions", [])
            if not legal:
                break
            # 选聚能（最大 index 在 legal 里）
            gather_candidate = max((i for i in legal if i < 8), default=legal[0])
            ws.send_json({"type": "action", "action": {
                "kind": "skill" if gather_candidate < 8 else "switch",
                "index": gather_candidate if gather_candidate < 8 else gather_candidate - 8,
            }})
            msg = ws.receive_json()
            # 接下来可能是 state + action_request，或 state + battle_end
            if msg.get("type") == "battle_end":
                return
            # 下一消息
            next_msg = ws.receive_json()
            if next_msg.get("type") == "battle_end":
                return
            action_req = next_msg
