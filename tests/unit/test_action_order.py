import pytest
from rkrl.core.action import Action, SkillAction, SwitchAction
from rkrl.core.battle import Battle
from tests.unit.test_battle import make_battle


def test_active_switch_always_first():
    """主动切换永远先于任何技能。"""
    b = make_battle()
    # P0 主动切换，P1 用技能
    actions = [
        SwitchAction(side=0, target_index=1),
        SkillAction(side=1, skill_index=0),
    ]
    order = b.compute_action_order(actions)
    assert order[0].side == 0  # 切换先
    assert order[1].side == 1


def test_both_switch_speed_order():
    """双方都切：速度快的先。"""
    b = make_battle()
    # 改 P0 active 速度低于 P1
    p0 = b.state.sides[0].active
    p1 = b.state.sides[1].active
    p0.stat_stages["spd"] = 0
    p1.stat_stages["spd"] = 0
    p0.stats = type(p0.stats)(**{**p0.stats.__dict__, "spd": 50})
    p1.stats = type(p1.stats)(**{**p1.stats.__dict__, "spd": 100})
    actions = [
        SwitchAction(side=0, target_index=1),
        SwitchAction(side=1, target_index=1),
    ]
    order = b.compute_action_order(actions)
    assert order[0].side == 1  # P1 速度快，先切


def test_skill_priority_higher_first():
    """技能先制度高的先。"""
    b = make_battle()

    class FakeSkillAction:
        def __init__(self, side, priority, speed):
            self.kind = "skill"
            self.side = side
            self.priority = priority
            self.speed = speed
    actions = [FakeSkillAction(0, 1, 50), FakeSkillAction(1, 0, 100)]
    order = b._order_by_priority_speed(actions, switches_first=False)
    assert order[0].side == 0  # priority 高先


def test_same_speed_same_priority_random():
    """同速同先制：随机。"""
    b = make_battle()
    p0 = b.state.sides[0].active
    p1 = b.state.sides[1].active
    p0.stat_stages["spd"] = 0
    p1.stat_stages["spd"] = 0
    # 让两者速度相同
    p0.stats = type(p0.stats)(**{**p0.stats.__dict__, "spd": 80})
    p1.stats = type(p1.stats)(**{**p1.stats.__dict__, "spd": 80})

    class FakeSkillAction:
        def __init__(self, side):
            self.kind = "skill"
            self.side = side
            self.priority = 0
            self.speed = 80
    actions = [FakeSkillAction(0), FakeSkillAction(1)]
    seen = set()
    for _ in range(20):
        order = b._order_by_priority_speed(actions, switches_first=False)
        seen.add(order[0].side)
    # 同速随机：20 次内应该两种顺序都出现过
    assert seen == {0, 1}
