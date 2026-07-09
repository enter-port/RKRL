import pytest
from rkrl.core.modifier import apply_modifiers, check_immunity
from rkrl.core.models import Modifier as ModifierDef


def test_no_modifiers_returns_base():
    assert apply_modifiers([], "energy_max", 10) == 10


def test_add_modifier():
    mods = [ModifierDef(target="energy_max", op="add", value=5, priority=0)]
    assert apply_modifiers(mods, "energy_max", 10) == 15


def test_mul_modifier():
    mods = [ModifierDef(target="energy_max", op="mul", value=1.5, priority=0)]
    assert apply_modifiers(mods, "energy_max", 10) == 15.0


def test_override_modifier_wins():
    mods = [
        ModifierDef(target="energy_max", op="add", value=5, priority=0),
        ModifierDef(target="energy_max", op="override", value=20, priority=0),
        ModifierDef(target="energy_max", op="mul", value=1.5, priority=0),
    ]
    assert apply_modifiers(mods, "energy_max", 10) == 20


def test_override_last_one_wins():
    mods = [
        ModifierDef(target="energy_max", op="override", value=20, priority=5),
        ModifierDef(target="energy_max", op="override", value=30, priority=0),
    ]
    # 同 op 内按 priority 升序遍历，后写入胜出 → priority 高 (5) 胜出 → 20
    assert apply_modifiers(mods, "energy_max", 10) == 20


def test_order_override_then_mul_then_add():
    """顺序：先 add，再 mul，最后 override。"""
    mods = [
        ModifierDef(target="energy_max", op="override", value=100, priority=0),
        ModifierDef(target="energy_max", op="mul", value=2.0, priority=0),
        ModifierDef(target="energy_max", op="add", value=3, priority=0),
    ]
    # base=10, add 先: 10+3=13, mul 再: 13*2=26, override 后: 100
    # 但 override 优先级最高 → 最终 100
    assert apply_modifiers(mods, "energy_max", 10) == 100


def test_only_targeted_modifiers_apply():
    mods = [
        ModifierDef(target="energy_init", op="add", value=99, priority=0),
        ModifierDef(target="energy_max", op="add", value=5, priority=0),
    ]
    assert apply_modifiers(mods, "energy_max", 10) == 15


def test_check_immunity_positive():
    mods = [
        ModifierDef(target="type_immunity", op="immune", value=1.0,
                     condition={"type": "poison"}),
    ]
    assert check_immunity(mods, "poison") is True


def test_check_immunity_negative():
    mods = [
        ModifierDef(target="type_immunity", op="immune", value=1.0,
                     condition={"type": "poison"}),
    ]
    assert check_immunity(mods, "fire") is False
