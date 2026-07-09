import pytest
from rkrl.core.termination import check_termination, terminate_by_turn_limit
from tests.unit.test_battle import make_battle


def test_no_termination_when_both_have_mp():
    b = make_battle()
    check_termination(b)
    assert b.state.ended is False
    assert b.state.winner is None


def test_terminate_when_side0_mp_zero():
    b = make_battle()
    b.state.sides[0].magic_points = 0
    check_termination(b)
    assert b.state.ended is True
    assert b.state.winner == 1


def test_terminate_when_side1_mp_zero():
    b = make_battle()
    b.state.sides[1].magic_points = 0
    check_termination(b)
    assert b.state.ended is True
    assert b.state.winner == 0


def test_both_mp_zero_is_draw():
    b = make_battle()
    b.state.sides[0].magic_points = 0
    b.state.sides[1].magic_points = 0
    check_termination(b)
    assert b.state.ended is True
    assert b.state.winner is None  # 平局


def test_turn_limit_terminates_by_hp():
    b = make_battle()
    # 设定不同 HP（确保两边 stats 相同，hp 不同）
    p0 = b.state.sides[0]
    p1 = b.state.sides[1]
    for sprite in p0.bag + p1.bag:
        sprite.stats = type(sprite.stats)(hp=200, atk=50, matk=40, df=60, mdf=60, spd=70)
    for sprite in p0.bag:
        sprite.hp = 100
    for sprite in p1.bag:
        sprite.hp = 50
    terminate_by_turn_limit(b)
    assert b.state.ended is True
    assert b.state.winner == 0  # HP 多者胜


def test_turn_limit_same_hp_is_draw():
    b = make_battle()
    p0 = b.state.sides[0]
    p1 = b.state.sides[1]
    for sprite in p0.bag + p1.bag:
        sprite.stats = type(sprite.stats)(hp=200, atk=50, matk=40, df=60, mdf=60, spd=70)
        sprite.hp = 100
    terminate_by_turn_limit(b)
    assert b.state.ended is True
    assert b.state.winner is None
