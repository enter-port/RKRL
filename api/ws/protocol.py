"""WS 协议辅助：消息构造。"""
from __future__ import annotations

import hashlib
import json


def make_state_msg(state: dict, turn: int) -> dict:
    state_str = json.dumps(state, sort_keys=True, default=str)
    state_hash = hashlib.md5(state_str.encode()).hexdigest()[:8]
    return {
        "type": "state", "state": state, "turn": turn, "state_hash": state_hash,
    }


def make_event_msg(event: dict) -> dict:
    return {"type": "event", "event": event}


def make_action_request(side: str, legal_actions: list[int]) -> dict:
    return {"type": "action_request", "side": side, "legal_actions": legal_actions}


def make_battle_end(winner: int | None) -> dict:
    return {"type": "battle_end", "winner": winner}
