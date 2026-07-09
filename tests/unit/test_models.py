import pytest
from rkrl.core.models import BaseStats, Nature, Sprite, Ability, Skill, HookSpec


def test_base_stats_creation():
    s = BaseStats(hp=100, atk=50, matk=40, df=60, mdf=60, spd=70)
    assert s.hp == 100
    assert s.spd == 70


def test_base_stats_immutable():
    s = BaseStats(hp=100, atk=50, matk=40, df=60, mdf=60, spd=70)
    with pytest.raises(Exception):
        s.hp = 200  # frozen


def test_nature_neutral():
    n = Nature(name="坦率", up=None, down=None)
    assert n.modifier("atk") == 0.0
    assert n.modifier("hp") == 0.0


def test_nature_up_only():
    n = Nature(name="孤独", up="atk", down="df")
    assert n.modifier("atk") == 0.2
    assert n.modifier("df") == -0.1
    assert n.modifier("hp") == 0.0


def test_sprite_creation():
    s = Sprite(
        id="spr_001",
        name="测试精灵",
        types=("fire",),
        base=BaseStats(hp=100, atk=50, matk=40, df=60, mdf=60, spd=70),
        learnable_skills=("sk_001",),
        selectable_abilities=("ab_001",),
        default_ability="ab_001",
        nature=Nature(name="坦率", up=None, down=None),
        iv_focus=("atk", "spd", "hp"),
    )
    assert s.id == "spr_001"
    assert len(s.iv_focus) == 3


def test_skill_minimal():
    sk = Skill(id="sk_001", name="撞击", skill_type="normal",
               damage_class="physical", tactic_class="attack", power=40)
    assert sk.energy_cost == 0
    assert sk.can_counter is False
    assert sk.effects == ()


def test_ability_with_hook():
    ab = Ability(
        id="ab_001", name="测试特性", description="测试",
        hooks=(HookSpec(event="on_display_power", handler_ref="ef_x", priority=0),),
        passive_modifiers=(),
    )
    assert ab.hooks[0].handler_ref == "ef_x"
