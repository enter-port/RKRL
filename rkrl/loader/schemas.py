"""Pydantic 数据模型。"""
from __future__ import annotations

from typing import Literal, Any
from pydantic import BaseModel, Field, field_validator


class BaseStatsData(BaseModel):
    hp: int
    atk: int
    matk: int
    df: int
    mdf: int
    spd: int


class NatureData(BaseModel):
    name: str
    up: Literal["hp", "atk", "matk", "df", "mdf", "spd"] | None = None
    down: Literal["hp", "atk", "matk", "df", "mdf", "spd"] | None = None


class SpriteData(BaseModel):
    id: str
    name: str
    types: list[str]
    base: BaseStatsData
    learnable_skills: list[str]
    selectable_abilities: list[str]
    default_ability: str
    nature: NatureData
    iv_focus: list[str] = Field(default_factory=list)

    @field_validator("iv_focus")
    @classmethod
    def validate_iv_focus(cls, v):
        if len(v) > 3:
            raise ValueError("iv_focus 最多 3 维")
        for x in v:
            if x not in ("hp", "atk", "matk", "df", "mdf", "spd"):
                raise ValueError(f"iv_focus 非法维度 {x}")
        return v


class HookSpecData(BaseModel):
    event: str
    handler_ref: str
    priority: int = 0
    condition: dict[str, Any] | None = None
    params: dict[str, Any] | None = None


class ModifierData(BaseModel):
    target: str
    op: Literal["add", "mul", "override", "immune"]
    value: float
    condition: dict[str, Any] | None = None
    priority: int = 0


class AbilityData(BaseModel):
    id: str
    name: str
    description: str
    hooks: list[HookSpecData] = Field(default_factory=list)
    passive_modifiers: list[ModifierData] = Field(default_factory=list)


class EffectSpecData(BaseModel):
    hook: str
    handler_ref: str
    priority: int = 0
    condition: dict[str, Any] | None = None
    params: dict[str, Any] | None = None


class SkillData(BaseModel):
    id: str
    name: str
    skill_type: str
    damage_class: Literal["physical", "magical", "status"]
    tactic_class: Literal["attack", "defense", "state"]
    power: int = 0
    energy_cost: int = 0
    hp_cost: int = 0
    priority: int = 0
    can_counter: bool = False
    combo_tag: bool = False
    effects: list[EffectSpecData] = Field(default_factory=list)
