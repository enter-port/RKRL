from rkrl.core.battle import Battle, detect_counter
from rkrl.core.models import Skill
from tests.unit.test_battle import make_battle


def make_test_skill(skill_id, tactic, can_counter=False):
    return Skill(
        id=skill_id, name=skill_id, skill_type="normal",
        damage_class="physical", tactic_class=tactic,
        power=40, can_counter=can_counter,
    )


def test_no_counter_when_no_can_counter():
    """双方都攻击但都没 can_counter：无应对。"""
    sk_atk = make_test_skill("sk_a", "attack", can_counter=False)
    result = detect_counter(
        attacker_skill=sk_atk,  # P0 用
        defender_skill=sk_atk,  # P1 用
    )
    assert result is None  # 无应对


def test_attack_counters_state():
    """P0 用 attack(can_counter=True)，P1 用 state：P0 应对 P1。"""
    sk_atk = make_test_skill("sk_a", "attack", can_counter=True)
    sk_state = make_test_skill("sk_s", "state")
    # attacker_skill = P0, defender_skill = P1
    result = detect_counter(attacker_skill=sk_atk, defender_skill=sk_state)
    assert result == 0  # P0 应对


def test_state_counters_defense():
    sk_state = make_test_skill("sk_s", "state", can_counter=True)
    sk_def = make_test_skill("sk_d", "defense")
    result = detect_counter(attacker_skill=sk_def, defender_skill=sk_state)
    # P0 用 defense, P1 用 state(can_counter) → P1 应对 P0
    assert result == 1


def test_defense_counters_attack():
    sk_def = make_test_skill("sk_d", "defense", can_counter=True)
    sk_atk = make_test_skill("sk_a", "attack")
    result = detect_counter(attacker_skill=sk_atk, defender_skill=sk_def)
    # P0 attack, P1 defense(can_counter) → P1 应对 P0
    assert result == 1


def test_attack_vs_attack_no_counter():
    """攻 vs 攻：无应对（攻应对状，不是攻应对攻）。"""
    sk1 = make_test_skill("sk_a1", "attack", can_counter=True)
    sk2 = make_test_skill("sk_a2", "attack", can_counter=True)
    result = detect_counter(attacker_skill=sk1, defender_skill=sk2)
    assert result is None
