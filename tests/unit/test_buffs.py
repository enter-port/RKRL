import pytest
from rkrl.core.effects.buffs import BuffInstance, apply_buff, tick_buff, clear_non_persistent
from rkrl.core.events import Event
from tests.unit.test_battle import make_battle


def test_apply_buff_adds_to_active_buffs():
    b = make_battle()
    sprite = b.state.sides[0].active
    apply_buff(battle=b, sprite=sprite, buff_id="buf_burn",
               layers=1, max_layers=9, polarity="debuff",
               persistent_on_switch=False, expires_in=None, hooks=())
    assert "buf_burn" in sprite.active_buffs
    assert sprite.active_buffs["buf_burn"].layers == 1


def test_apply_buff_stacks_layers():
    b = make_battle()
    sprite = b.state.sides[0].active
    apply_buff(battle=b, sprite=sprite, buff_id="buf_burn", layers=1,
               max_layers=9, polarity="debuff",
               persistent_on_switch=False, expires_in=None, hooks=())
    apply_buff(battle=b, sprite=sprite, buff_id="buf_burn", layers=2,
               max_layers=9, polarity="debuff",
               persistent_on_switch=False, expires_in=None, hooks=())
    assert sprite.active_buffs["buf_burn"].layers == 3


def test_apply_buff_respects_max_layers():
    b = make_battle()
    sprite = b.state.sides[0].active
    apply_buff(battle=b, sprite=sprite, buff_id="buf_burn", layers=20,
               max_layers=9, polarity="debuff",
               persistent_on_switch=False, expires_in=None, hooks=())
    assert sprite.active_buffs["buf_burn"].layers == 9


def test_clear_non_persistent_on_switch():
    b = make_battle()
    sprite = b.state.sides[0].active
    apply_buff(battle=b, sprite=sprite, buff_id="buf_burn", layers=1,
               max_layers=9, polarity="debuff",
               persistent_on_switch=False, expires_in=None, hooks=())
    apply_buff(battle=b, sprite=sprite, buff_id="buf_freeze", layers=1,
               max_layers=9, polarity="debuff",
               persistent_on_switch=True, expires_in=None, hooks=())
    clear_non_persistent(sprite, b)
    assert "buf_burn" not in sprite.active_buffs
    assert "buf_freeze" in sprite.active_buffs


def test_tick_buff_fires_handlers():
    b = make_battle()
    sprite = b.state.sides[0].active
    sprite.stats = type(sprite.stats)(hp=1000, atk=50, matk=40, df=60, mdf=60, spd=70)
    sprite.hp = 1000

    # 注册 ef_damage_pct handler
    from rkrl.core.handlers import register, HANDLERS
    test_name = "ef_damage_pct_for_test_unique"
    @register(test_name)
    def _damage(ctx):
        per_layer = ctx.handler_params.get("per_layer", 0.0)
        layers = ctx.subject.active_buffs["buf_burn"].layers
        max_hp = ctx.subject.stats.hp
        ctx.subject.take_damage(int(max_hp * per_layer * layers))

    try:
        apply_buff(battle=b, sprite=sprite, buff_id="buf_burn", layers=3,
                   max_layers=9, polarity="debuff",
                   persistent_on_switch=False, expires_in=None,
                   hooks=(("on_buff_tick", test_name, {"per_layer": 0.04}),))
        initial_hp = sprite.hp
        tick_buff(battle=b, sprite=sprite)
        # 3 层 × 0.04 × 1000 = 120
        assert sprite.hp == initial_hp - 120
    finally:
        HANDLERS.pop(test_name, None)
