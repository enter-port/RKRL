import pytest
from rkrl.core.battle import Battle
from rkrl.core.action import SwitchAction
from rkrl.core.events import Event
from tests.unit.test_battle import make_battle


def test_active_switch_changes_active_index():
    b = make_battle()
    fired = []
    def hook(ctx): fired.append(("switch_out", ctx.side_index))
    def hook_in(ctx): fired.append(("switch_in", ctx.side_index))
    b.bus.register(Event.ON_SWITCH_OUT, hook)
    b.bus.register(Event.ON_SWITCH_IN, hook_in)

    # P0 主动切换到 index 1
    b.execute_switch(side_idx=0, target_index=1)
    assert b.state.sides[0].active_index == 1
    # 触发了 switch_out + switch_in
    assert ("switch_out", 0) in fired
    assert ("switch_in", 0) in fired


def test_switch_to_same_sprite_raises():
    b = make_battle()
    with pytest.raises(ValueError):
        b.execute_switch(side_idx=0, target_index=0)


def test_switch_to_fainted_sprite_raises():
    b = make_battle()
    b.state.sides[0].bag[1].fainted = True
    with pytest.raises(ValueError):
        b.execute_switch(side_idx=0, target_index=1)


def test_clear_non_persistent_buffs_on_switch():
    """切换时清掉 non-persistent buff。"""
    b = make_battle()
    rt = b.state.sides[0].active
    # 手动加 buff
    from rkrl.core.effects.buffs import BuffInstance
    rt.active_buffs["buf_test"] = BuffInstance(
        buff_id="buf_test", polarity="debuff", layers=1,
        max_layers=9, persistent_on_switch=False, expires_in=None, hooks=(),
    )
    b.execute_switch(side_idx=0, target_index=1)
    # 切回去（切回来后原来的 buff 应该已清）
    b.execute_switch(side_idx=0, target_index=0)
    assert "buf_test" not in b.state.sides[0].active.active_buffs


def test_forced_replace_on_faint():
    """力竭后强制补位。"""
    b = make_battle()
    b.state.sides[0].active.fainted = True
    # 选 index 1 替补
    b.forced_replace(side_idx=0, target_index=1)
    assert b.state.sides[0].active_index == 1
    assert b.state.sides[0].active.fainted is False


def test_forced_replace_decrement_magic_points():
    """力竭触发扣魔力值。"""
    b = make_battle()
    initial_mp = b.state.sides[0].magic_points
    b.state.sides[0].active.fainted = True
    b.forced_replace(side_idx=0, target_index=1)
    assert b.state.sides[0].magic_points == initial_mp - 1
