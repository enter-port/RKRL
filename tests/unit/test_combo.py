from rkrl.core.effects.combo import compute_combo_count
from rkrl.core.effects.buffs import apply_buff
from tests.unit.test_battle import make_battle


def test_combo_count_no_buffs():
    b = make_battle()
    sprite = b.state.sides[0].active
    assert compute_combo_count(battle=b, sprite=sprite) == 1


def test_combo_count_additive():
    b = make_battle()
    sprite = b.state.sides[0].active
    apply_buff(battle=b, sprite=sprite, buff_id="buf_combo_add", layers=2,
               max_layers=99, polarity="buff",
               persistent_on_switch=False, expires_in=None,
               hooks=(("on_damage_calc", "ef_noop", {"combo_add": 1}),))
    # 每层 +1 → 2 层 +2 → combo = 1 + 2 = 3
    assert compute_combo_count(battle=b, sprite=sprite) == 3


def test_combo_count_multiplicative():
    b = make_battle()
    sprite = b.state.sides[0].active
    apply_buff(battle=b, sprite=sprite, buff_id="buf_combo_mul", layers=1,
               max_layers=99, polarity="buff",
               persistent_on_switch=False, expires_in=None,
               hooks=(("on_damage_calc", "ef_noop", {"combo_mul": 1.5}),))
    # 1 + 0 = 1，再 × 1.5 = 1.5 → 取整 1
    assert compute_combo_count(battle=b, sprite=sprite) == 1


def test_combo_count_add_then_mul():
    """先加后乘：(1+2)*2 = 6"""
    b = make_battle()
    sprite = b.state.sides[0].active
    apply_buff(battle=b, sprite=sprite, buff_id="buf_combo_add", layers=2,
               max_layers=99, polarity="buff",
               persistent_on_switch=False, expires_in=None,
               hooks=(("on_damage_calc", "ef_noop", {"combo_add": 1}),))
    apply_buff(battle=b, sprite=sprite, buff_id="buf_combo_mul", layers=1,
               max_layers=99, polarity="buff",
               persistent_on_switch=False, expires_in=None,
               hooks=(("on_damage_calc", "ef_noop", {"combo_mul": 2.0}),))
    # (1+2) * 2 = 6
    assert compute_combo_count(battle=b, sprite=sprite) == 6
