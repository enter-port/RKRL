"""Reward 函数：默认 sparse；ShapingReward 可选组件。"""
from __future__ import annotations

from typing import Any, Protocol


class RewardFn(Protocol):
    def __call__(self, transition, state, perspective: int) -> float: ...


class SparseReward:
    """默认：胜利 +1，失败/平局/进行中 0。"""
    def __call__(self, transition, state, perspective: int) -> float:
        if not state.ended:
            return 0.0
        if state.winner is None:
            return 0.0  # 平局
        return 1.0 if state.winner == perspective else 0.0


class ShapingReward:
    """可选 shaping 组件。默认全关。"""
    def __init__(self, enabled_components: set[str] | None = None,
                 weights: dict[str, float] | None = None):
        self.enabled = enabled_components or set()
        self.weights = weights or {
            "damage_diff": 0.001,
            "hp_ratio_diff": 1.0,
            "magic_points_diff": 0.1,
            "energy_advantage": 0.01,
        }

    def __call__(self, transition, state, perspective: int) -> float:
        if not state.ended:
            # 进行中：按启用组件算
            r = 0.0
            foe = 1 - perspective
            self_side = state.sides[perspective]
            opp_side = state.sides[foe]
            if "hp_ratio_diff" in self.enabled:
                pct_self = self._side_hp_pct(self_side)
                pct_opp = self._side_hp_pct(opp_side)
                r += self.weights["hp_ratio_diff"] * (pct_self - pct_opp)
            if "magic_points_diff" in self.enabled:
                r += self.weights["magic_points_diff"] * (self_side.magic_points - opp_side.magic_points)
            if "energy_advantage" in self.enabled:
                r += self.weights["energy_advantage"] * (self_side.active.energy - opp_side.active.energy) / 10.0
            return r

        # 终局：用 sparse
        if state.winner is None:
            return 0.0
        return 1.0 if state.winner == perspective else 0.0

    def _side_hp_pct(self, side) -> float:
        sum_hp = sum(s.hp for s in side.bag)
        sum_max = sum(s.stats.hp for s in side.bag if s.stats)
        return sum_hp / sum_max if sum_max > 0 else 0.0


class CustomReward:
    """用户传 callable。"""
    def __init__(self, fn):
        self._fn = fn

    def __call__(self, transition, state, perspective: int) -> float:
        return self._fn(transition, state, perspective)
