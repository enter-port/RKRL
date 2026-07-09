from rkrl.core.handlers import get_handler
from rkrl.core.events import EventContext, Event
from rkrl.core.effects.buffs import apply_buff, BuffInstance
from tests.unit.test_battle import make_battle


def test_ef_apply_buff():
    """ef_apply_buff 给对手上 buff。"""
    b = make_battle()
    ctx = EventContext(
        event=Event.ON_AFTER_DAMAGE, engine=b,
        subject=b.state.sides[0].active,
        target=b.state.sides[1].active,
        side_index=0,
        handler_params={"buff_id": "buf_test", "target": "foe", "layers": 1,
                       "max_layers": 9, "polarity": "debuff",
                       "persistent_on_switch": False, "expires_in": 3,
                       "hooks": ()},
    )
    get_handler("ef_apply_buff")(ctx)
    assert "buf_test" in b.state.sides[1].active.active_buffs


def test_ef_power_mul():
    """ef_power_mul 把 displayed_power 乘倍率。"""
    b = make_battle()
    ctx = EventContext(
        event=Event.ON_DISPLAY_POWER, engine=b,
        subject=b.state.sides[0].active,
        displayed_power=80,
        handler_params={"mul": 1.5},
    )
    get_handler("ef_power_mul")(ctx)
    assert ctx.displayed_power == 120.0


def test_ef_power_add():
    b = make_battle()
    ctx = EventContext(
        event=Event.ON_DISPLAY_POWER, engine=b,
        displayed_power=80,
        handler_params={"add": 20},
    )
    get_handler("ef_power_add")(ctx)
    assert ctx.displayed_power == 100.0


def test_ef_damage_pct():
    """ef_damage_pct：按 max_hp 百分比扣血。"""
    b = make_battle()
    sprite = b.state.sides[0].active
    sprite.stats = type(sprite.stats)(hp=1000, atk=50, matk=40, df=60, mdf=60, spd=70)
    sprite.hp = 1000
    # 给 sprite 加个 fake buff 模拟 layers
    sprite.active_buffs["buf_x"] = BuffInstance(
        buff_id="buf_x", polarity="debuff", layers=2, max_layers=9,
        persistent_on_switch=False, expires_in=None, hooks=(),
    )
    ctx = EventContext(
        event=Event.ON_BUFF_TICK, engine=b,
        subject=sprite,
        side_index=0,
        payload={"buff_id": "buf_x"},
        handler_params={"per_layer": 0.05, "of": "max_hp", "target": "self"},
    )
    get_handler("ef_damage_pct")(ctx)
    # 1000 * 0.05 * 2 = 100
    assert sprite.hp == 900


def test_ef_stat_stage_up():
    """ef_stat_stage_up：能力等级提升。"""
    b = make_battle()
    sprite = b.state.sides[0].active
    ctx = EventContext(
        event=Event.ON_AFTER_DAMAGE, engine=b,
        subject=sprite,
        side_index=0,
        handler_params={"stat": "atk", "stages": 1, "target": "self"},
    )
    initial = sprite.stat_stages["atk"]
    get_handler("ef_stat_stage_up")(ctx)
    assert sprite.stat_stages["atk"] == initial + 1


def test_ef_apply_mark():
    b = make_battle()
    ctx = EventContext(
        event=Event.ON_AFTER_DAMAGE, engine=b,
        side_index=0,
        subject=b.state.sides[0].active,
        handler_params={"mark_id": "mk_test", "polarity": "positive",
                       "target": "self_side", "expires_in": None, "hooks": ()},
    )
    get_handler("ef_apply_mark")(ctx)
    assert b.state.sides[0].positive_mark is not None
