"""Action 编码：[0, MAX_SKILLS) 为技能；[MAX_SKILLS, MAX_SKILLS+BAG) 为切换。"""
from __future__ import annotations

from rkrl import config
from rkrl.core.action import Action, SkillAction, SwitchAction


ACTION_SPACE_SIZE = config.MAX_SKILLS_PER_SPRITE + config.BAG_SIZE


def encode_action(a: Action) -> int:
    if getattr(a, "kind", None) == "skill":
        return a.skill_index
    elif getattr(a, "kind", None) == "switch":
        return config.MAX_SKILLS_PER_SPRITE + a.target_index
    raise ValueError(f"非法 action kind {getattr(a, 'kind', None)!r}")


def decode_action(n: int) -> Action:
    if n < config.MAX_SKILLS_PER_SPRITE:
        return SkillAction(side=0, skill_index=n)
    return SwitchAction(side=0, target_index=n - config.MAX_SKILLS_PER_SPRITE)
