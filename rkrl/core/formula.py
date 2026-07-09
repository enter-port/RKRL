"""公式实现：属性计算 + 伤害计算。"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal

from rkrl import config
from rkrl.core.models import Nature, StatName


def compute_stat(stat: StatName, base: int, iv: int, nature: Nature) -> int:
    """按洛克王国:世界公式计算能力值（不含 level，PVP 公式无 level 项）。"""
    nature_mod = nature.modifier(stat)

    if stat == "hp":
        # 生命 = [1.7*base + 0.85*iv + 70] * (1+mod) + 100
        raw = (
            config.STAT_FORMULA_HP_BASE_COEF * base
            + config.STAT_FORMULA_HP_IV_COEF * iv
            + config.STAT_FORMULA_HP_CONST
        ) * (1 + nature_mod) + config.STAT_FORMULA_HP_FINAL_CONST
    elif stat in ("atk", "matk", "df", "mdf", "spd"):
        # 其他 = [1.1*base + 0.55*iv + 10] * (1+mod) + 50
        raw = (
            config.STAT_FORMULA_OTHER_BASE_COEF * base
            + config.STAT_FORMULA_OTHER_IV_COEF * iv
            + config.STAT_FORMULA_OTHER_CONST
        ) * (1 + nature_mod) + config.STAT_FORMULA_OTHER_FINAL_CONST
    else:
        raise ValueError(f"compute_stat: 非法 stat name {stat!r}")

    return int(math.floor(raw))


def compute_stat_stage_buff(atk_stage: int, df_stage: int) -> float:
    """能力等级对伤害的修正：分子=我方升+敌方降；分母=我方降+敌方升。每层 10%。"""
    atk_up = max(0, atk_stage)
    atk_down = max(0, -atk_stage)
    df_up = max(0, df_stage)
    df_down = max(0, -df_stage)

    numerator = 1.0 + config.STAT_STAGE_PER_LAYER * atk_up + config.STAT_STAGE_PER_LAYER * df_down
    denominator = 1.0 + config.STAT_STAGE_PER_LAYER * atk_down + config.STAT_STAGE_PER_LAYER * df_up
    return numerator / denominator


@dataclass(frozen=True)
class DamageInputs:
    atk: float
    df: float
    displayed_power: float
    stat_stage_buff: float
    stab: float
    type_mult: float
    weather_mod: float
    damage_reduction: float  # 0~1
    combo_count: int


def compute_damage(inputs: DamageInputs) -> int:
    """完整伤害公式：见 spec §2.4。"""
    raw = (
        inputs.atk / inputs.df
        * config.DAMAGE_BASE_COEF
        * inputs.displayed_power
        * inputs.stat_stage_buff
        * inputs.stab
        * inputs.type_mult
        * inputs.weather_mod
        * (1.0 - inputs.damage_reduction)
        * inputs.combo_count
    )
    dmg = int(math.floor(raw))
    if dmg < 0:
        return 0
    if dmg > config.DAMAGE_CAP:
        return config.DAMAGE_CAP
    return dmg
