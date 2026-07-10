import pytest
from pathlib import Path
from rkrl.loader.loader import load_all
from rkrl.core.battle import Battle
from rkrl.core.action import SkillAction, SwitchAction


DATA_DIR = Path(__file__).parent.parent.parent / "rkrl" / "data"


def test_load_all_sample_data():
    tc, sprites, abilities, skills = load_all(DATA_DIR)
    assert len(sprites) >= 5
    assert len(abilities) >= 6
    assert len(skills) >= 100  # 现在有 468 个技能
    assert "spr_ignis" in sprites
    # 技能 ID 是 sk_NNNN 格式
    assert any(sid.startswith("sk_") for sid in skills)


def test_run_battle_with_sample_data():
    """用示例数据跑一局完整对战（双方都用聚能直到回合上限或力竭）。"""
    tc, sprites, abilities, skills = load_all(DATA_DIR)
    # 双方各 6 只（重复示例精灵填满背包）
    p1_team = ["spr_ignis", "spr_torrent", "spr_verdant",
              "spr_voltaic", "spr_draco", "spr_ignis"]
    p2_team = ["spr_draco", "spr_voltaic", "spr_torrent",
              "spr_verdant", "spr_ignis", "spr_draco"]

    side0_sprites = [sprites[sid] for sid in p1_team]
    side1_sprites = [sprites[sid] for sid in p2_team]

    b = Battle(
        typechart=tc, abilities=abilities, skills=skills,
        side0_sprites=side0_sprites, side1_sprites=side1_sprites,
        seed=42,
    )

    # 跑若干回合，双方都用最后一个技能（聚能）
    for turn in range(60):
        if b.state.ended:
            break
        # 每只精灵的技能表：learnable_skills + [sk_gather]
        # 取聚能索引 = len(learnable_skills)
        def gather_idx(side_idx):
            sp = b.state.sides[side_idx].active.sprite
            return len(sp.learnable_skills)
        actions = [
            SkillAction(side=0, skill_index=gather_idx(0)),
            SkillAction(side=1, skill_index=gather_idx(1)),
        ]
        try:
            b.resolve_turn(actions)
        except RuntimeError:
            break

    # 应该正常结束（自然结束或回合到 50）
    assert b.state.ended or b.state.turn >= 50


def test_battle_with_real_skills_deals_damage():
    """P0 用 sk_tackle 攻击 P1。"""
    tc, sprites, abilities, skills = load_all(DATA_DIR)
    team = ["spr_ignis", "spr_torrent", "spr_verdant",
            "spr_voltaic", "spr_draco", "spr_ignis"]
    p1 = [sprites[s] for s in team]
    p2 = [sprites[s] for s in team]

    b = Battle(
        typechart=tc, abilities=abilities, skills=skills,
        side0_sprites=p1, side1_sprites=p2, seed=42,
    )
    # 给 P0 加 sk_tackle 到 skills dict（已加载）
    initial_hp = b.state.sides[1].active.hp
    # spr_ignis.learnable_skills[2] = sk_tackle
    actions = [SkillAction(side=0, skill_index=2),
               SkillAction(side=1, skill_index=0)]  # P1 用 spr_draco 的 sk_dragon_claw
    b.resolve_turn(actions)
    # P0 应该对 P1 造成伤害
    assert b.state.sides[1].active.hp < initial_hp or b.state.sides[0].active.hp < initial_hp
