import pytest
from api.schemas import (
    BattleConfig, BattleCreateRequest, BattleSnapshot,
    ActionRequest, WSMessage,
)


def test_battle_create_request_valid():
    req = BattleCreateRequest(
        side0_sprite_ids=["spr_ignis"] * 6,
        side1_sprite_ids=["spr_draco"] * 6,
        seed=42,
    )
    assert req.seed == 42


def test_battle_snapshot_has_required_fields():
    snap = BattleSnapshot(
        battle_id="b1", turn=0, ended=False, winner=None,
        sides=[{"magic_points": 4, "active": None, "bag": [], "positive_mark": None, "negative_mark": None}] * 2,
        weather=None, weather_turns=0,
    )
    assert snap.battle_id == "b1"


def test_action_request_skill():
    a = ActionRequest(kind="skill", index=2)
    assert a.kind == "skill"
    assert a.index == 2


def test_ws_message_state():
    m = WSMessage(type="state", state={"turn": 0}, turn=0, state_hash="abc")
    assert m.type == "state"


def test_ws_message_action_request_msg():
    m = WSMessage(type="action_request", side="p1", legal_actions=[0, 1, 2])
    assert m.legal_actions == [0, 1, 2]
