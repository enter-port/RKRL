"""属性相克表。"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

# 双属性合成规则（用户提供）
DOUBLE_WEAK = 3.0
DOUBLE_RESIST = 0.25
WEAK_AND_RESIST = 1.0


@dataclass(frozen=True)
class TypeChart:
    matrix: dict[str, dict[str, float]]

    def single_multiplier(self, atk_type: str, def_type: str) -> float:
        """单属性对单属性的倍率；未定义返回 1.0。"""
        return self.matrix.get(atk_type, {}).get(def_type, 1.0)

    def multi_multiplier(self, atk_type: str, def_types: tuple[str, ...]) -> float:
        """双属性合成：双弱 3.0、双抗 0.25、一强一抗 1.0，其余按倍率相乘。"""
        if len(def_types) == 1:
            return self.single_multiplier(atk_type, def_types[0])

        parts = [self.single_multiplier(atk_type, t) for t in def_types]
        if all(p == 2.0 for p in parts):
            return DOUBLE_WEAK
        if all(p == 0.5 for p in parts):
            return DOUBLE_RESIST
        if 2.0 in parts and 0.5 in parts:
            return WEAK_AND_RESIST
        # 其余情况（含 1.0）按倍率相乘
        prod = 1.0
        for p in parts:
            prod *= p
        return prod


def load_typechart(path: Path | str) -> TypeChart:
    """从 JSON 文件加载 typechart。文件格式见 data/typechart.json。"""
    p = Path(path)
    data = json.loads(p.read_text(encoding="utf-8"))
    return TypeChart(matrix=data["matrix"])
