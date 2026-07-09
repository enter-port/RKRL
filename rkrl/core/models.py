"""核心数据模型（frozen dataclass）。"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from rkrl import config

StatName = Literal["hp", "atk", "matk", "df", "mdf", "spd"]


@dataclass(frozen=True)
class BaseStats:
    """六维基础数值。"""
    hp: int
    atk: int
    matk: int
    df: int
    mdf: int
    spd: int


@dataclass(frozen=True)
class Nature:
    """性格。up 维 +20%，down 维 -10%，未涉及维 0%。"""
    name: str
    up: StatName | None
    down: StatName | None

    def modifier(self, stat: StatName) -> float:
        if self.up is not None and stat == self.up:
            return config.NATURE_UP_MULT
        if self.down is not None and stat == self.down:
            return config.NATURE_DOWN_MULT
        return 0.0
