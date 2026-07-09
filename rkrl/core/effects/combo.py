"""连击系统：combo_count = (1 + Σadd) × Πmul，向下取整。"""
from __future__ import annotations

import math


def compute_combo_count(battle, sprite) -> int:
    """根据精灵身上所有 buff 的 combo_add / combo_mul params 计算 combo_count。"""
    total_add = 0
    total_mul = 1.0
    for buff in sprite.active_buffs.values():
        for hook in buff.hooks:
            # hook 结构可能是 (event_name, handler_ref, params) 三元组或更长
            if not isinstance(hook, tuple) or len(hook) < 3:
                continue
            params = hook[2]
            if params is None:
                continue
            if "combo_add" in params:
                total_add += params["combo_add"] * buff.layers
            if "combo_mul" in params:
                total_mul *= params["combo_mul"] ** buff.layers
    result = (1 + total_add) * total_mul
    return max(1, int(math.floor(result)))
