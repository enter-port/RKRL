"""验证复杂条件效果系统的研究。

覆盖：
- 条件评估器（foe_has_freeze / foe_replaced_this_turn 等）
- 状态追踪（first_strike / counter_succeeded / defeated_foe flags）
- 动态值 handler（ef_dynamic_power_from_foe_energy_cost 等）
- 特殊动作 handler（ef_hp_ratio_swap / ef_buff_swap 等）
"""
import pytest
from pathlib import Path

from rkrl.conditions import check_condition
from rkrl.core.events import Event, EventContext
from rkrl.core.battle import Battle
from rkrl.core.action import SkillAction, SwitchAction
from rkrl.core.effects.buffs import apply_buff
from rkrl.loader.loader import load_all


DATA_DIR = Path(__file__).parent.parent.parent / "rkrl" / "data"


@pytest.fixture
def loaded_data():
    return load_all(DATA_DIR)


def make_battle(loaded_data, seed=42):
    tc, sprites, abilities, skills = loaded_data
    return Battle(
        typechart=tc, abilities=abilities, skills=skills,
        side0_sprites=[sprites["spr_ignis"]] * 6,
        side1_sprites=[sprites["spr_draco"]] * 6,
        seed=seed,
    )


# ========== 条件评估器 ==========

def test_condition_empty_always_true(loaded_data):
    b = make_battle(loaded_data)
    ctx = EventContext(event=Event.ON_AFTER_DAMAGE, engine=b, side_index=0,
                       subject=b.state.sides[0].active, target=b.state.sides[1].active)
    assert check_condition(None, ctx) is True
    assert check_condition({}, ctx) is True


def test_condition_foe_has_freeze(loaded_data):
    b = make_battle(loaded_data)
    # P1 加上 freeze buff
    apply_buff(battle=b, sprite=b.state.sides[1].active,
               buff_id="buf_freeze", layers=1, max_layers=9, polarity="debuff",
               persistent_on_switch=False, expires_in=None, hooks=())
    # P0 视角检查"对手有冻结"
    ctx = EventContext(event=Event.ON_AFTER_DAMAGE, engine=b, side_index=0,
                       subject=b.state.sides[0].active, target=b.state.sides[1].active)
    assert check_condition({"type": "foe_has_freeze"}, ctx) is True
    assert check_condition({"type": "foe_has_buff", "buff_id": "buf_freeze"}, ctx) is True
    assert check_condition({"type": "foe_has_buff", "buff_id": "buf_poison"}, ctx) is False


def test_condition_foe_energy_zero(loaded_data):
    b = make_battle(loaded_data)
    b.state.sides[1].active.energy = 0
    ctx = EventContext(event=Event.ON_AFTER_DAMAGE, engine=b, side_index=0,
                       subject=b.state.sides[0].active, target=b.state.sides[1].active)
    assert check_condition({"type": "foe_energy_zero"}, ctx) is True
    assert check_condition({"type": "foe_energy_lte", "n": 2}, ctx) is True


def test_condition_self_hp_below(loaded_data):
    b = make_battle(loaded_data)
    p0 = b.state.sides[0].active
    p0.hp = int(p0.stats.hp * 0.3)  # 30%
    ctx = EventContext(event=Event.ON_AFTER_DAMAGE, engine=b, side_index=0,
                       subject=p0, target=b.state.sides[1].active)
    assert check_condition({"type": "self_hp_below", "pct": 0.5}, ctx) is True
    assert check_condition({"type": "self_hp_above", "pct": 0.5}, ctx) is False


def test_condition_and_or_not(loaded_data):
    b = make_battle(loaded_data)
    p1 = b.state.sides[1].active
    p1.energy = 0
    ctx = EventContext(event=Event.ON_AFTER_DAMAGE, engine=b, side_index=0,
                       subject=b.state.sides[0].active, target=p1)
    # AND
    assert check_condition({"and": [{"type": "foe_energy_zero"}, {"type": "always"}]}, ctx) is True
    assert check_condition({"and": [{"type": "foe_energy_zero"}, {"type": "self_hp_below", "pct": 0.1}]}, ctx) is False
    # OR
    assert check_condition({"or": [{"type": "foe_energy_zero"}, {"type": "self_hp_below", "pct": 0.1}]}, ctx) is True
    # NOT
    assert check_condition({"not": {"type": "foe_energy_zero"}}, ctx) is False


# ========== 状态追踪 ==========

def test_first_strike_flag_set(loaded_data):
    """出手快的本回合 first_strike flag 应该被设置。"""
    b = make_battle(loaded_data)
    # P0 active 速度比 P1 快
    p0 = b.state.sides[0].active
    p1 = b.state.sides[1].active
    p0.stats = type(p0.stats)(**{**p0.stats.__dict__, "spd": 200})
    p1.stats = type(p1.stats)(**{**p1.stats.__dict__, "spd": 50})

    # 跑一回合（双方用聚能）
    g0 = len(p0.sprite.learnable_skills)
    g1 = len(p1.sprite.learnable_skills)
    b.resolve_turn([SkillAction(side=0, skill_index=g0),
                    SkillAction(side=1, skill_index=g1)])

    # P0 应该先手 flag 已设置过（reset 后变 _last_turn）
    assert b.state.flags.get("side_0_first_strike_last_turn") is True or \
           b.state.flags.get("side_0_first_strike_this_turn") is True


def test_defeated_foe_flag(loaded_data):
    """力竭补位时设置 defeated_foe flag。"""
    b = make_battle(loaded_data)
    # 让 P1 active 直接力竭
    b.state.sides[1].active.fainted = True
    b.forced_replace(side_idx=1, target_index=2)
    # P0 应该有 defeated_foe_this_turn flag
    assert b.state.flags.get("side_0_defeated_foe_this_turn") is True


def test_skills_used_counter(loaded_data):
    """使用技能后 skills_used_count 应该 +1。"""
    b = make_battle(loaded_data)
    p0 = b.state.sides[0].active
    initial = p0.skills_used_count
    # 用聚能
    gather_idx = len(p0.sprite.learnable_skills)
    b.execute_skill(user_side=0, skill=b.skills[b.gather_skill_id])
    assert p0.skills_used_count == initial + 1


def test_times_attacked_counter(loaded_data):
    """被攻击后 times_attacked 应该 +1。"""
    b = make_battle(loaded_data)
    tc, sprites, abilities, skills = loaded_data
    # 找一个有威力的攻击技能
    from rkrl.core.models import Skill
    atk_skill = Skill(id="sk_test_atk", name="测试攻击", skill_type="normal",
                      damage_class="physical", tactic_class="attack",
                      power=10, energy_cost=0)
    b.skills[atk_skill.id] = atk_skill
    p1 = b.state.sides[1].active
    initial = p1.times_attacked
    b.execute_skill(user_side=0, skill=atk_skill)
    assert p1.times_attacked == initial + 1


# ========== 动态值 handlers ==========

def test_dynamic_power_from_foe_energy_cost(loaded_data):
    """ef_dynamic_power_from_foe_energy_cost 按 opponent 技能总能耗 × multiplier 计算。"""
    b = make_battle(loaded_data)
    foe = b.state.sides[1].active
    # 计算 foe 所有技能能耗
    expected_cost = sum(b.skills[sid].energy_cost for sid in foe.sprite.learnable_skills
                        if sid in b.skills)
    expected_cost += b.skills[b.gather_skill_id].energy_cost

    ctx = EventContext(event=Event.ON_DISPLAY_POWER, engine=b, side_index=0,
                       subject=b.state.sides[0].active, target=foe,
                       handler_params={"multiplier": 10.0})
    from rkrl.core.handlers import get_handler
    get_handler("ef_dynamic_power_from_foe_energy_cost")(ctx)
    assert ctx.displayed_power == expected_cost * 10.0


def test_double_foe_buff_layers(loaded_data):
    """ef_double_foe_buff_layers 翻倍对手 buff 层数。"""
    b = make_battle(loaded_data)
    foe = b.state.sides[1].active
    apply_buff(battle=b, sprite=foe, buff_id="buf_poison", layers=3,
               max_layers=9, polarity="debuff",
               persistent_on_switch=False, expires_in=None, hooks=())
    assert foe.active_buffs["buf_poison"].layers == 3

    ctx = EventContext(event=Event.ON_AFTER_DAMAGE, engine=b, side_index=0,
                       subject=b.state.sides[0].active, target=foe,
                       handler_params={"buff_id": "buf_poison"})
    from rkrl.core.handlers import get_handler
    get_handler("ef_double_foe_buff_layers")(ctx)
    assert foe.active_buffs["buf_poison"].layers == 6


def test_hp_ratio_swap(loaded_data):
    """ef_hp_ratio_swap 交换双方 HP 比例。"""
    b = make_battle(loaded_data)
    p0 = b.state.sides[0].active
    p1 = b.state.sides[1].active
    # 设定：P0 HP 50%，P1 HP 100%
    p0.hp = p0.stats.hp // 2
    p1.hp = p1.stats.hp
    initial_p0_ratio = p0.hp / p0.stats.hp
    initial_p1_ratio = p1.hp / p1.stats.hp

    ctx = EventContext(event=Event.ON_AFTER_DAMAGE, engine=b, side_index=0,
                       subject=p0, target=p1, handler_params={})
    from rkrl.core.handlers import get_handler
    get_handler("ef_hp_ratio_swap")(ctx)
    # 应该交换
    assert abs(p0.hp / p0.stats.hp - initial_p1_ratio) < 0.05
    assert abs(p1.hp / p1.stats.hp - initial_p0_ratio) < 0.05


def test_buff_swap(loaded_data):
    """ef_buff_swap 交换双方 buff。"""
    b = make_battle(loaded_data)
    p0 = b.state.sides[0].active
    p1 = b.state.sides[1].active
    apply_buff(battle=b, sprite=p0, buff_id="buf_burn", layers=2, max_layers=9,
               polarity="debuff", persistent_on_switch=False, expires_in=None, hooks=())

    assert "buf_burn" in p0.active_buffs
    assert "buf_burn" not in p1.active_buffs

    ctx = EventContext(event=Event.ON_AFTER_DAMAGE, engine=b, side_index=0,
                       subject=p0, target=p1, handler_params={})
    from rkrl.core.handlers import get_handler
    get_handler("ef_buff_swap")(ctx)
    assert "buf_burn" not in p0.active_buffs
    assert "buf_burn" in p1.active_buffs


def test_double_self_combo(loaded_data):
    """ef_double_self_combo 翻倍连击数。"""
    b = make_battle(loaded_data)
    ctx = EventContext(event=Event.ON_DAMAGE_CALC, engine=b, side_index=0,
                       subject=b.state.sides[0].active, target=b.state.sides[1].active,
                       combo_count=3, handler_params={})
    from rkrl.core.handlers import get_handler
    get_handler("ef_double_self_combo")(ctx)
    assert ctx.combo_count == 6


# ========== 条件效果在战斗中实际触发 ==========

def test_conditional_effect_skipped_when_condition_false(loaded_data):
    """带 _condition 的 effect 当条件为 False 时不执行。

    用一个 mock skill 测试：effect 是 noop 带 _condition。
    """
    b = make_battle(loaded_data)
    from rkrl.core.models import Skill, EffectSpec

    # 写一个带"若敌方有冻结"条件的 effect
    cond_skill = Skill(
        id="sk_test_cond", name="测试条件", skill_type="normal",
        damage_class="status", tactic_class="state", power=0,
        effects=(
            EffectSpec(
                hook="on_after_damage",
                handler_ref="ef_apply_buff",
                params={
                    "buff_id": "buf_poison", "target": "foe", "layers": 5,
                    "max_layers": 9, "polarity": "debuff",
                    "persistent_on_switch": False, "expires_in": None,
                    "hooks": [],
                    "_condition": {"type": "foe_has_freeze"},
                },
            ),
        ),
    )
    b.skills[cond_skill.id] = cond_skill

    # P1 没有 freeze → effect 不应该执行
    foe_before = dict(b.state.sides[1].active.active_buffs)
    b.execute_skill(user_side=0, skill=cond_skill)
    # P1 没中毒
    assert "buf_poison" not in b.state.sides[1].active.active_buffs

    # 现在给 P1 加 freeze
    apply_buff(battle=b, sprite=b.state.sides[1].active,
               buff_id="buf_freeze", layers=1, max_layers=9, polarity="debuff",
               persistent_on_switch=False, expires_in=None, hooks=())
    # 再用 cond_skill
    b.execute_skill(user_side=0, skill=cond_skill)
    assert "buf_poison" in b.state.sides[1].active.active_buffs
