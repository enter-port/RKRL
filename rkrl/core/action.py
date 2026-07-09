"""动作定义：用技能 / 主动切换。"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class Action:
    """动作基类。"""
    side: int  # 0 或 1


@dataclass(frozen=True)
class SkillAction(Action):
    skill_index: int = 0  # 精灵技能表里的索引
    kind: Literal["skill"] = "skill"


@dataclass(frozen=True)
class SwitchAction(Action):
    target_index: int = 0  # 背包里的索引
    kind: Literal["switch"] = "switch"


def action_priority(action: Action) -> int:
    """主动切换 priority = +inf；技能 priority = skill.priority。"""
    if getattr(action, "kind", None) == "switch":
        return 1_000_000  # 主动切换永远最先
    return 0  # skill.priority 由 battle 在裁定时取
