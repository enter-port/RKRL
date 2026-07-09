import pytest
from rkrl.core.battle import Battle
from rkrl.core.action import SkillAction
from rkrl.core.models import Skill
from tests.unit.test_battle import make_battle


def make_skill(skill_id="sk_test", power=40, energy_cost=2, tactic="attack"):
    return Skill(
        id=skill_id, name=skill_id, skill_type="normal",
        damage_class="physical", tactic_class=tactic,
        power=power, energy_cost=energy_cost,
    )


def test_execute_skill_deals_damage():
    b = make_battle()
    sk = make_skill(power=40)
    b.skills[sk.id] = sk
    # 把 sk 加到 P0 active 精灵的技能表
    p0_sprite = b.state.sides[0].active.sprite
    # 修改 frozen Sprite 需要重建；这里简化通过 mock skill_index=0 用现有 sk_a
    # 直接构造：把 sk_a 作为可用技能
    b.skills["sk_a"] = sk

    initial_hp = b.state.sides[1].active.hp
    b.execute_skill(user_side=0, skill=sk)
    # P1 HP 应该下降（伤害 > 0）
    assert b.state.sides[1].active.hp < initial_hp


def test_execute_skill_consumes_energy():
    b = make_battle()
    sk = make_skill(power=40, energy_cost=3)
    b.skills["sk_a"] = sk
    initial_energy = b.state.sides[0].active.energy
    b.execute_skill(user_side=0, skill=sk)
    assert b.state.sides[0].active.energy == initial_energy - 3


def test_execute_skill_insufficient_energy_no_effect():
    b = make_battle()
    sk = make_skill(power=40, energy_cost=99)
    b.skills["sk_a"] = sk
    b.state.sides[0].active.energy = 5
    initial_hp = b.state.sides[1].active.hp
    # 不够能量 → 不执行
    b.execute_skill(user_side=0, skill=sk)
    assert b.state.sides[1].active.hp == initial_hp  # 没造成伤害
    assert b.state.sides[0].active.energy == 5  # 没扣能量


def test_execute_skill_marks_seen_skills():
    """用过的技能加入 seen_skills（被对手侦察到）。"""
    b = make_battle()
    sk = make_skill(skill_id="sk_unique")
    b.skills["sk_unique"] = sk
    # 临时给 P0 active 加这个技能
    # 简化：直接调用 execute_skill
    b.execute_skill(user_side=0, skill=sk)
    # 对手 P1 应该侦察到 P0 用了 sk_unique
    assert "sk_unique" in b.state.sides[0].active.seen_skills
