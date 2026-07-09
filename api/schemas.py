"""API 请求/响应 Pydantic 模型。"""
from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, Field


class BattleCreateRequest(BaseModel):
    side0_sprite_ids: list[str] = Field(..., min_length=6, max_length=6)
    side1_sprite_ids: list[str] = Field(..., min_length=6, max_length=6)
    side0_abilities: list[str] | None = None
    side1_abilities: list[str] | None = None
    side1_policy: Literal["random", "rule", "human"] = "human"
    seed: int | None = None


class BattleConfig(BaseModel):
    battle_id: str
    side0_sprite_ids: list[str]
    side1_sprite_ids: list[str]
    seed: int | None


class SpriteSnapshot(BaseModel):
    id: str
    name: str
    types: list[str]
    hp: int
    hp_max: int
    hp_ratio: float
    energy: int
    fainted: bool
    seen_skills: list[str] = []
    stat_stages: dict[str, int] | None = None
    active_buffs: list[dict] | None = None


class SideSnapshot(BaseModel):
    magic_points: int
    active: SpriteSnapshot | None
    bag: list[SpriteSnapshot]
    positive_mark: dict | None
    negative_mark: dict | None


class BattleSnapshot(BaseModel):
    battle_id: str
    turn: int
    ended: bool
    winner: int | None
    sides: list[SideSnapshot]
    weather: str | None
    weather_turns: int


class ActionRequest(BaseModel):
    kind: Literal["skill", "switch"]
    index: int


class WSMessage(BaseModel):
    """WS 双向消息封装。"""
    type: Literal[
        "state", "event", "action_request", "battle_end",
        "action", "sync_request", "ping", "pong",
    ]
    state: dict | None = None
    event: dict | None = None
    side: Literal["p1", "p2"] | None = None
    legal_actions: list[int] | None = None
    winner: int | None = None
    action: dict | None = None
    turn: int | None = None
    state_hash: str | None = None


class BattleCreated(BaseModel):
    battle_id: str
    config: BattleConfig


class ErrorResponse(BaseModel):
    error: str
    detail: str | None = None
