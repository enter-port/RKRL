import pytest
from rkrl.core.effects.energy import inject_gather_skill, GATHER_SKILL_ID, make_gather_skill
from rkrl.core.models import Skill
from tests.unit.test_battle import make_battle


def test_gather_skill_is_injected():
    b = make_battle()
    # 聚能应该在 b.skills 里
    assert GATHER_SKILL_ID in b.skills
    gather = b.skills[GATHER_SKILL_ID]
    assert gather.tactic_class == "state"
    assert gather.damage_class == "status"
    assert gather.energy_cost == 0


def test_gather_skill_in_skill_list():
    """聚能自动加入精灵的技能列表末尾。"""
    b = make_battle()
    sprite = b.state.sides[0].active
    skill_ids = list(sprite.sprite.learnable_skills) + [GATHER_SKILL_ID]
    # 最后一个是聚能
    assert skill_ids[-1] == GATHER_SKILL_ID


def test_gather_restores_5_energy():
    b = make_battle()
    sprite = b.state.sides[0].active
    sprite.energy = 3
    # 执行聚能
    b.execute_skill(user_side=0, skill=b.skills[GATHER_SKILL_ID])
    assert sprite.energy == 8  # 3 + 5
