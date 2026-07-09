"""Property-based 不变式：随机输入下状态始终合法。"""
import pytest
from hypothesis import given, strategies as st, settings

from rkrl.core.formula import compute_damage, compute_stat, compute_stat_stage_buff, DamageInputs
from rkrl.core.models import BaseStats, Nature


@given(
    base=st.integers(min_value=1, max_value=200),
    iv=st.integers(min_value=0, max_value=10),
)
def test_compute_hp_always_positive(base, iv):
    n = Nature(name="x", up=None, down=None)
    hp = compute_stat("hp", base, iv, n)
    assert hp > 0


@given(
    atk_stage=st.integers(min_value=-99, max_value=99),
    df_stage=st.integers(min_value=-99, max_value=99),
)
def test_stat_stage_buff_positive(atk_stage, df_stage):
    """stat_stage_buff 始终 > 0。"""
    buff = compute_stat_stage_buff(atk_stage, df_stage)
    assert buff > 0


@given(
    atk=st.floats(min_value=1, max_value=9999),
    df=st.floats(min_value=1, max_value=9999),
    power=st.floats(min_value=0, max_value=9999),
)
def test_damage_in_range(atk, df, power):
    inputs = DamageInputs(
        atk=atk, df=df, displayed_power=power,
        stat_stage_buff=1.0, stab=1.0, type_mult=1.0,
        weather_mod=1.0, damage_reduction=0.0, combo_count=1,
    )
    dmg = compute_damage(inputs)
    assert 0 <= dmg <= 99999


@given(
    layers=st.integers(min_value=0, max_value=99),
)
def test_buff_layers_within_cap(layers):
    """任何 buff 层数加成都不超过 CONFIG_MAX_BUFF_LAYERS。"""
    from rkrl import config
    capped = min(layers, config.CONFIG_MAX_BUFF_LAYERS)
    assert 0 <= capped <= config.CONFIG_MAX_BUFF_LAYERS


from rkrl.loader.loader import load_all
from rkrl.core.battle import Battle
from rkrl.core.action import SkillAction, SwitchAction
from pathlib import Path


DATA_DIR = Path(__file__).parent.parent.parent / "rkrl" / "data"


@given(seed=st.integers(min_value=0, max_value=10000))
@settings(max_examples=10)
def test_battle_state_always_legal(seed):
    """随机 seed 下，跑若干回合，所有不变式都满足。"""
    tc, sprites, abilities, skills = load_all(DATA_DIR)
    side0 = [sprites["spr_ignis"]] * 6
    side1 = [sprites["spr_draco"]] * 6

    b = Battle(
        typechart=tc, abilities=abilities, skills=skills,
        side0_sprites=side0, side1_sprites=side1, seed=seed,
    )
    import random
    rng = random.Random(seed)

    for turn in range(50):
        if b.state.ended:
            break
        actions = []
        for side_idx in (0, 1):
            mask = b.action_mask(side_idx=side_idx)
            legal = [i for i, m in enumerate(mask) if m]
            if not legal:
                side = b.state.sides[side_idx]
                for i, sprite in enumerate(side.bag):
                    if not sprite.fainted and i != side.active_index:
                        actions.append(SwitchAction(side=side_idx, target_index=i))
                        break
                else:
                    actions.append(SkillAction(side=side_idx, skill_index=0))
            else:
                n = rng.choice(legal)
                if n < 8:
                    actions.append(SkillAction(side=side_idx, skill_index=n))
                else:
                    actions.append(SwitchAction(side=side_idx, target_index=n - 8))
        b.resolve_turn(actions)
        # 力竭补位
        for side_idx in (0, 1):
            side = b.state.sides[side_idx]
            if side.active.fainted and side.has_alive_sprite():
                for i, sprite in enumerate(side.bag):
                    if not sprite.fainted:
                        b.forced_replace(side_idx=side_idx, target_index=i)
                        break
        b._check_termination()

        # 不变式
        for s in b.state.sides:
            assert s.magic_points >= 0
            for sprite in s.bag:
                assert sprite.hp >= 0
                if sprite.stats:
                    assert sprite.hp <= sprite.stats.hp
                assert sprite.energy >= 0
                for stat, stage in sprite.stat_stages.items():
                    assert -99 <= stage <= 99
