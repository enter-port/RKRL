"""BattleState → observation dict（结构化，无图像）。"""
from __future__ import annotations

from typing import Any


def serialize_state(battle, perspective: int) -> dict[str, Any]:
    """从 perspective 视角（0 或 1）序列化战场状态。"""
    if perspective not in (0, 1):
        raise ValueError(f"perspective 必须 0 或 1，实际 {perspective}")
    foe = 1 - perspective
    self_side = battle.state.sides[perspective]
    opp_side = battle.state.sides[foe]

    return {
        "self": _serialize_side(self_side),
        "opp": _serialize_side(opp_side),
        "field": {
            "weather": battle.state.weather,
            "weather_turns": battle.state.weather_turns,
            "turn": battle.state.turn,
        },
    }


def _serialize_side(side) -> dict[str, Any]:
    return {
        "magic_points": side.magic_points,
        "active": _serialize_sprite(side.active),
        "bag": [
            _serialize_sprite(sprite, include_full=False)
            for i, sprite in enumerate(side.bag)
        ],
        "positive_mark": _serialize_mark(side.positive_mark),
        "negative_mark": _serialize_mark(side.negative_mark),
    }


def _serialize_sprite(sprite, include_full: bool = True) -> dict[str, Any]:
    data = {
        "id": sprite.sprite.id,
        "name": sprite.sprite.name,
        "types": list(sprite.sprite.types),
        "hp": sprite.hp,
        "hp_max": sprite.stats.hp if sprite.stats else 0,
        "hp_ratio": (sprite.hp / sprite.stats.hp) if sprite.stats and sprite.stats.hp > 0 else 0.0,
        "energy": sprite.energy,
        "fainted": sprite.fainted,
        "seen_skills": list(sprite.seen_skills),
    }
    if include_full:
        data["stat_stages"] = dict(sprite.stat_stages)
        data["active_buffs"] = [
            {"buff_id": b.buff_id, "polarity": b.polarity, "layers": b.layers}
            for b in sprite.active_buffs.values()
        ]
    return data


def _serialize_mark(mark) -> dict[str, Any] | None:
    if mark is None:
        return None
    return {
        "mark_id": mark.mark_id,
        "polarity": mark.polarity,
        "applied_turn": mark.applied_turn,
        "expires_in": mark.expires_in,
    }
