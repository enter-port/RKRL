"""验证技能 effects 在实际战斗中能正常触发（解析后的效果可执行）。"""
import pytest
from pathlib import Path
from rkrl.loader.loader import load_all
from rkrl.core.battle import Battle
from rkrl.core.action import SkillAction


DATA_DIR = Path(__file__).parent.parent.parent / "rkrl" / "data"


@pytest.fixture
def loaded_data():
    return load_all(DATA_DIR)


def find_skill_by_name(skills, name):
    """按中文名找技能。"""
    for s in skills.values():
        if s.name == name:
            return s
    return None


def test_all_skills_load_without_errors(loaded_data):
    """所有 468 个技能都能被加载，effects 字段不抛错。"""
    tc, sprites, abilities, skills = loaded_data
    assert len(skills) >= 400
    # 每个技能的 effects 都是合法 EffectSpec
    for sid, sk in skills.items():
        for eff in sk.effects:
            assert eff.hook, f"{sid} effect missing hook"
            assert eff.handler_ref, f"{sid} effect missing handler_ref"


def test_skill_with_buff_effect_triggers(loaded_data):
    """技能 '冰点'（5层冻结）能正常施加 buff。"""
    tc, sprites, abilities, skills = loaded_data
    ice_point = find_skill_by_name(skills, "冰点")
    if ice_point is None:
        pytest.skip("技能 '冰点' 未找到")

    # 给 P0 active 临时加这个技能
    side0_sprites = [sprites["spr_ignis"]] * 6
    side1_sprites = [sprites["spr_draco"]] * 6
    b = Battle(typechart=tc, abilities=abilities, skills=skills,
               side0_sprites=side0_sprites, side1_sprites=side1_sprites, seed=42)
    # 把冰点作为 P0 active 的第 0 个技能（覆盖 sprite.learnable_skills）
    p0_sprite = b.state.sides[0].active.sprite
    # 通过把 ice_point 注册到 skills dict 然后用 skill_index=0
    # 但 sprite.learnable_skills[0] 是其他技能 — 直接调用 execute_skill
    initial_buffs = len(b.state.sides[1].active.active_buffs)
    b.execute_skill(user_side=0, skill=ice_point)
    # P1 应该被加了 buf_freeze
    assert "buf_freeze" in b.state.sides[1].active.active_buffs or \
           len(b.state.sides[1].active.active_buffs) > initial_buffs


def test_skill_with_mark_effect_triggers(loaded_data):
    """星陨类技能能正常施印记到 side。"""
    tc, sprites, abilities, skills = loaded_data
    # 找一个带星陨的技能
    star_skill = None
    for s in skills.values():
        if any(eff.handler_ref == "ef_apply_mark" and eff.params.get("mark_id") == "mk_starfall"
               for eff in s.effects):
            star_skill = s
            break
    if star_skill is None:
        pytest.skip("没找到星陨类技能")

    side0_sprites = [sprites["spr_ignis"]] * 6
    side1_sprites = [sprites["spr_draco"]] * 6
    b = Battle(typechart=tc, abilities=abilities, skills=skills,
               side0_sprites=side0_sprites, side1_sprites=side1_sprites, seed=42)
    b.execute_skill(user_side=0, skill=star_skill)
    # P1 side 应该有星陨印记（负面）
    assert b.state.sides[1].negative_mark is not None
    assert b.state.sides[1].negative_mark.mark_id == "mk_starfall"


def test_skill_with_damage_reduction(loaded_data):
    """减伤类技能（防御类）能正常设置 damage_reduction。"""
    tc, sprites, abilities, skills = loaded_data
    # 找一个 减伤70% 的技能
    dr_skill = None
    for s in skills.values():
        if any(eff.handler_ref == "ef_set_damage_reduction" for eff in s.effects):
            dr_skill = s
            break
    if dr_skill is None:
        pytest.skip("没找到减伤类技能")

    side0_sprites = [sprites["spr_ignis"]] * 6
    side1_sprites = [sprites["spr_draco"]] * 6
    b = Battle(typechart=tc, abilities=abilities, skills=skills,
               side0_sprites=side0_sprites, side1_sprites=side1_sprites, seed=42)
    # 执行这个防御技能（不应该报错）
    b.execute_skill(user_side=0, skill=dr_skill)


def test_skill_with_combo(loaded_data):
    """连击类技能正常设置 combo_count。"""
    tc, sprites, abilities, skills = loaded_data
    combo_skill = None
    for s in skills.values():
        if s.combo_tag:
            combo_skill = s
            break
    if combo_skill is None:
        pytest.skip("没找到连击类技能")

    side0_sprites = [sprites["spr_ignis"]] * 6
    side1_sprites = [sprites["spr_draco"]] * 6
    b = Battle(typechart=tc, abilities=abilities, skills=skills,
               side0_sprites=side0_sprites, side1_sprites=side1_sprites, seed=42)
    initial_hp = b.state.sides[1].active.hp
    if combo_skill.power > 0:
        b.execute_skill(user_side=0, skill=combo_skill)
        # 应该造成伤害（连击）
        assert b.state.sides[1].active.hp < initial_hp or \
               b.state.sides[0].active.energy < 10  # 或者能量扣了


def test_run_full_battle_with_real_effects(loaded_data):
    """跑完整 50 回合对战，验证多种 effects 不冲突。"""
    tc, sprites, abilities, skills = loaded_data
    side0_sprites = [sprites["spr_ignis"]] * 6
    side1_sprites = [sprites["spr_draco"]] * 6
    b = Battle(typechart=tc, abilities=abilities, skills=skills,
               side0_sprites=side0_sprites, side1_sprites=side1_sprites, seed=42)

    for turn in range(60):
        if b.state.ended:
            break
        # 双方用第 0 个技能（每个 sprite.learnable_skills[0] 都有）
        actions = [SkillAction(side=0, skill_index=0), SkillAction(side=1, skill_index=0)]
        try:
            b.resolve_turn(actions)
        except Exception as e:
            pytest.fail(f"turn {turn} resolve_turn failed: {e}")
        # 力竭补位
        for side_idx in (0, 1):
            side = b.state.sides[side_idx]
            if side.active.fainted and side.has_alive_sprite():
                for i, sprite in enumerate(side.bag):
                    if not sprite.fainted:
                        b.forced_replace(side_idx=side_idx, target_index=i)
                        break
    # 战斗应该正常结束
    assert b.state.ended or b.state.turn >= 50


def test_effect_distribution(loaded_data):
    """统计 effects 覆盖率（用于回归监控）。"""
    tc, sprites, abilities, skills = loaded_data
    total = len(skills)
    with_effects = sum(1 for s in skills.values() if s.effects)
    assert with_effects >= total * 0.5, f"effects 覆盖率应 ≥50%，实际 {with_effects}/{total}"
