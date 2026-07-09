"""核心数据模型（frozen dataclass）。"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

from rkrl import config

StatName = Literal["hp", "atk", "matk", "df", "mdf", "spd"]


@dataclass(frozen=True)
class BaseStats:
    """六维基础数值。"""
    hp: int
    atk: int
    matk: int
    df: int
    mdf: int
    spd: int


@dataclass(frozen=True)
class Nature:
    """性格。up 维 +20%，down 维 -10%，未涉及维 0%。"""
    name: str
    up: StatName | None
    down: StatName | None

    def modifier(self, stat: StatName) -> float:
        if self.up is not None and stat == self.up:
            return config.NATURE_UP_MULT
        if self.down is not None and stat == self.down:
            return config.NATURE_DOWN_MULT
        return 0.0


@dataclass(frozen=True)
class HookSpec:
    """事件钩子声明（出现在 ability/skill/buff/mark 数据里）。"""
    event: str  # Event 枚举值（str 形式，避免循环 import）
    handler_ref: str
    priority: int = 0
    condition: dict[str, Any] | None = None
    params: dict[str, Any] | None = None


@dataclass(frozen=True)
class Modifier:
    """被动修饰器。target 必须是 config 中预留的 8 个之一。"""
    target: Literal[
        "energy_max", "energy_init", "magic_cost_on_faint",
        "power_bonus", "damage_reduction", "speed",
        "type_immunity", "stat_stage_cap",
    ]
    op: Literal["add", "mul", "override", "immune"]
    value: float
    condition: dict[str, Any] | None = None
    priority: int = 0


@dataclass(frozen=True)
class EffectSpec:
    """技能/印记的副效果声明。"""
    hook: str  # Event 值
    handler_ref: str
    priority: int = 0
    condition: dict[str, Any] | None = None
    params: dict[str, Any] | None = None


@dataclass(frozen=True)
class Sprite:
    id: str
    name: str
    types: tuple[str, ...]
    base: BaseStats
    learnable_skills: tuple[str, ...]
    selectable_abilities: tuple[str, ...]
    default_ability: str
    nature: Nature
    iv_focus: tuple[StatName, ...]

    def __post_init__(self):
        if len(self.iv_focus) > 3:
            raise ValueError(f"Sprite {self.id}: iv_focus 最多 3 维，实际 {len(self.iv_focus)}")
        for iv in self.iv_focus:
            if iv not in ("hp", "atk", "matk", "df", "mdf", "spd"):
                raise ValueError(f"Sprite {self.id}: iv_focus 含非法维度 {iv}")


@dataclass(frozen=True)
class Ability:
    id: str
    name: str
    description: str
    hooks: tuple[HookSpec, ...]
    passive_modifiers: tuple[Modifier, ...] = ()


DamageClass = Literal["physical", "magical", "status"]
TacticClass = Literal["attack", "defense", "state"]


@dataclass(frozen=True)
class Skill:
    id: str
    name: str
    skill_type: str
    damage_class: DamageClass
    tactic_class: TacticClass
    power: int = 0
    energy_cost: int = 0
    hp_cost: int = 0
    priority: int = 0
    can_counter: bool = False
    combo_tag: bool = False
    effects: tuple[EffectSpec, ...] = ()
