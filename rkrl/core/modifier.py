"""Modifier 系统：被动特性的数值修饰。

应用顺序（spec §3.5）：
1. add（按 priority 升序累加）
2. mul（按 priority 升序累乘）
3. override（最后写入胜出；同 op 内按 priority 升序，后写胜出）
"""
from __future__ import annotations

from rkrl.core.models import Modifier


def apply_modifiers(modifiers: list[Modifier], target: str, base: float) -> float:
    """对 base 应用所有 target 匹配的 modifier。"""
    relevant = [m for m in modifiers if m.target == target]
    if not relevant:
        return base

    # 按 (op, priority) 分组并排序
    adds = sorted([m for m in relevant if m.op == "add"], key=lambda m: m.priority)
    muls = sorted([m for m in relevant if m.op == "mul"], key=lambda m: m.priority)
    overrides = sorted([m for m in relevant if m.op == "override"], key=lambda m: m.priority)

    result = base
    # 1. add
    for m in adds:
        result += m.value
    # 2. mul
    for m in muls:
        result *= m.value
    # 3. override（后写入胜出）
    for m in overrides:
        result = m.value

    return result


def check_immunity(modifiers: list[Modifier], target_type: str) -> bool:
    """检查是否对该 target_type 免疫（有 immune 类型的 modifier）。"""
    for m in modifiers:
        if m.op == "immune" and m.target == "type_immunity":
            cond = m.condition or {}
            if cond.get("type") == target_type:
                return True
    return False
