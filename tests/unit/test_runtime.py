import pytest
from rkrl.core.runtime import SpriteRuntime, SideState, BattleState
from rkrl.core.models import BaseStats, Sprite, Nature


def make_test_sprite(sprite_id="spr_test", types=("fire",)):
    return Sprite(
        id=sprite_id, name="测试", types=types,
        base=BaseStats(hp=100, atk=50, matk=40, df=60, mdf=60, spd=70),
        learnable_skills=("sk_a",), selectable_abilities=("ab_x",),
        default_ability="ab_x",
        nature=Nature(name="坦率", up=None, down=None),
        iv_focus=("hp",),
    )


def test_sprite_runtime_initial_state():
    sprite = make_test_sprite()
    rt = SpriteRuntime(sprite=sprite, level=100)
    # IV 来自 iv_focus
    assert rt.iv.hp == 10
    assert rt.iv.atk == 0
    # 能量默认 10
    assert rt.energy == 10
    # 能力等级初始化为 0
    assert rt.stat_stages["atk"] == 0
    assert rt.stat_stages["spd"] == 0
    # "hp" 不在 stat_stages
    assert "hp" not in rt.stat_stages
    # 未力竭
    assert rt.fainted is False
    # seen_skills 为空
    assert rt.seen_skills == set()


def test_sprite_runtime_take_damage():
    sprite = make_test_sprite()
    rt = SpriteRuntime(sprite=sprite, level=100)
    rt.stats = BaseStats(hp=200, atk=100, matk=80, df=120, mdf=120, spd=140)
    rt.hp = 200
    rt.take_damage(50)
    assert rt.hp == 150
    assert rt.fainted is False


def test_sprite_runtime_faint():
    sprite = make_test_sprite()
    rt = SpriteRuntime(sprite=sprite, level=100)
    rt.stats = BaseStats(hp=200, atk=100, matk=80, df=120, mdf=120, spd=140)
    rt.hp = 200
    rt.take_damage(250)
    assert rt.hp == 0
    assert rt.fainted is True


def test_side_state_initial():
    sprites = [make_test_sprite(f"spr_{i}") for i in range(6)]
    side = SideState(
        bag=[SpriteRuntime(sprite=s, level=100) for s in sprites],
        active_index=0,
        magic_points=4,
        is_ai=False,
    )
    assert side.magic_points == 4
    assert side.active_index == 0
    assert len(side.bag) == 6
    assert side.positive_mark is None
    assert side.negative_mark is None


def test_side_state_active_sprite():
    sprites = [make_test_sprite(f"spr_{i}") for i in range(6)]
    side = SideState(
        bag=[SpriteRuntime(sprite=s, level=100) for s in sprites],
        active_index=2,
        magic_points=4,
        is_ai=False,
    )
    assert side.active.sprite.id == "spr_2"


def test_battle_state_initial():
    sprites = [make_test_sprite(f"p1_{i}") for i in range(6)]
    p1 = SideState(
        bag=[SpriteRuntime(sprite=s, level=100) for s in sprites],
        active_index=0, magic_points=4, is_ai=False,
    )
    sprites2 = [make_test_sprite(f"p2_{i}") for i in range(6)]
    p2 = SideState(
        bag=[SpriteRuntime(sprite=s, level=100) for s in sprites2],
        active_index=0, magic_points=4, is_ai=True,
    )
    state = BattleState(sides=(p1, p2), turn=0, seed=42)
    assert state.turn == 0
    assert state.sides[0].is_ai is False
    assert state.sides[1].is_ai is True
    # RNG 可重现
    import random
    assert isinstance(state.rng, random.Random)
