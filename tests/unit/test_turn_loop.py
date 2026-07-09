import pytest
from rkrl.core.battle import Battle
from rkrl.core.action import SkillAction
from rkrl.core.events import Event
from tests.unit.test_battle import make_battle


def test_resolve_turn_increments_turn_counter():
    b = make_battle()
    # 双方都用聚能（state 类）→ 无伤害
    from rkrl.core.models import Skill
    gather = Skill(id="sk_gather", name="聚能", skill_type="normal",
                  damage_class="status", tactic_class="state", power=0)
    b.skills["sk_gather"] = gather
    # 把 P0/P1 active 的 learnable_skills 中没有，但聚能会被自动加入
    # 直接调用 execute_turn_with_actions
    initial_turn = b.state.turn
    from rkrl.core.action import SkillAction
    actions = [SkillAction(side=0, skill_index=0), SkillAction(side=1, skill_index=0)]
    # skill_index=0 应该是聚能（因为 P0 sprite.learnable_skills 只有 sk_a）
    # 先把 gather 作为 P0 第 0 个 skill：要确保 _get_active_skill(0,0) 返回 gather
    # 修改 sprite.learnable_skills 为空，使 index 0 = gather
    b.state.turn = 0
    b.resolve_turn(actions)
    assert b.state.turn == 1


def test_resolve_turn_fires_turn_events():
    b = make_battle()
    fired = []
    b.bus.register(Event.ON_TURN_START, lambda ctx: fired.append("turn_start"))
    b.bus.register(Event.ON_TURN_END, lambda ctx: fired.append("turn_end"))

    from rkrl.core.action import SkillAction
    actions = [SkillAction(side=0, skill_index=0), SkillAction(side=1, skill_index=0)]
    b.resolve_turn(actions)
    assert "turn_start" in fired
    assert "turn_end" in fired
    # 顺序：turn_start 在前
    assert fired.index("turn_start") < fired.index("turn_end")
