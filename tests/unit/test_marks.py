import pytest
from rkrl.core.effects.marks import apply_mark, tick_all
from rkrl.core.runtime import MarkInstance
from tests.unit.test_battle import make_battle


def test_apply_positive_mark():
    b = make_battle()
    apply_mark(battle=b, side_idx=0, mark_id="mk_atk_up",
               polarity="positive", applied_turn=0, expires_in=None, hooks=())
    assert b.state.sides[0].positive_mark is not None
    assert b.state.sides[0].positive_mark.mark_id == "mk_atk_up"


def test_apply_negative_mark():
    b = make_battle()
    apply_mark(battle=b, side_idx=0, mark_id="mk_atk_down",
               polarity="negative", applied_turn=0, expires_in=None, hooks=())
    assert b.state.sides[0].negative_mark is not None


def test_replace_same_polarity_mark():
    b = make_battle()
    apply_mark(battle=b, side_idx=0, mark_id="mk_a", polarity="positive",
               applied_turn=0, expires_in=None, hooks=())
    apply_mark(battle=b, side_idx=0, mark_id="mk_b", polarity="positive",
               applied_turn=1, expires_in=None, hooks=())
    # 后上的顶替
    assert b.state.sides[0].positive_mark.mark_id == "mk_b"


def test_mark_survives_switch():
    """印记切换精灵不消失。"""
    b = make_battle()
    apply_mark(battle=b, side_idx=0, mark_id="mk_x", polarity="positive",
               applied_turn=0, expires_in=None, hooks=())
    b.execute_switch(side_idx=0, target_index=1)
    assert b.state.sides[0].positive_mark is not None


def test_tick_all_marks():
    b = make_battle()
    apply_mark(battle=b, side_idx=0, mark_id="mk_x", polarity="positive",
               applied_turn=0, expires_in=None,
               hooks=(("on_mark_tick", "ef_noop", {}),))
    # 注册 ef_noop
    from rkrl.core.handlers import register, HANDLERS
    HANDLERS.clear()
    @register("ef_noop")
    def _noop(ctx): ctx.payload["called"] = True
    # 不会报错即可
    tick_all(b)
