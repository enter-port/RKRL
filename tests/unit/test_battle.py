import pytest
from rkrl.core.battle import Battle
from rkrl.core.models import BaseStats, Sprite, Nature, Ability
from rkrl.core.runtime import SpriteRuntime
from rkrl.core.typechart import TypeChart


def make_sprite(sprite_id, types=("fire",), ability="ab_neutral"):
    return Sprite(
        id=sprite_id, name=sprite_id, types=types,
        base=BaseStats(hp=100, atk=50, matk=40, df=60, mdf=60, spd=70),
        learnable_skills=("sk_a",), selectable_abilities=(ability,),
        default_ability=ability,
        nature=Nature(name="坦率", up=None, down=None),
        iv_focus=("hp", "atk"),
    )


def make_battle():
    tc = TypeChart(matrix={"fire": {"water": 0.5, "grass": 2.0}})
    p1_sprites = [make_sprite(f"p1_{i}") for i in range(6)]
    p2_sprites = [make_sprite(f"p2_{i}") for i in range(6)]
    abilities = {f"ab_neutral": Ability(id="ab_neutral", name="中性", description="", hooks=())}
    skills = {}  # 暂时为空
    return Battle(
        typechart=tc,
        abilities=abilities,
        skills=skills,
        side0_sprites=p1_sprites,
        side1_sprites=p2_sprites,
        seed=42,
    )


def test_battle_initializes_stats():
    b = make_battle()
    # 所有精灵能力值应被计算
    for side_idx in (0, 1):
        for sprite in b.state.sides[side_idx].bag:
            assert sprite.stats is not None
            assert sprite.stats.hp > 0
            assert sprite.hp == sprite.stats.hp


def test_battle_initial_energy_and_magic():
    b = make_battle()
    for side_idx in (0, 1):
        side = b.state.sides[side_idx]
        assert side.magic_points == 4
        for sprite in side.bag:
            assert sprite.energy == 10


def test_battle_seed_reproducible():
    b1 = make_battle()
    b2 = make_battle()
    # 同 seed → 同 rng 状态
    a1 = b1.state.rng.random()
    a2 = b2.state.rng.random()
    assert a1 == a2
