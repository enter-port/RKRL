import json
from pathlib import Path
import pytest
from rkrl.core.typechart import TypeChart, load_typechart


def test_typechart_single_type_lookup():
    tc = TypeChart(matrix={
        "fire": {"water": 0.5, "grass": 2.0, "fire": 0.5},
        "water": {"fire": 2.0, "grass": 0.5},
        "grass": {"water": 2.0, "fire": 0.5},
    })
    assert tc.single_multiplier("fire", "water") == 0.5
    assert tc.single_multiplier("fire", "grass") == 2.0
    assert tc.single_multiplier("fire", "dragon") == 1.0  # 未定义视为 1.0


def test_typechart_unknown_type_returns_one():
    tc = TypeChart(matrix={})
    assert tc.single_multiplier("xxx", "yyy") == 1.0


def test_multi_type_double_weak():
    """双弱点 = 3.0"""
    tc = TypeChart(matrix={"fire": {"grass": 2.0}, "ice": {"grass": 2.0}})
    assert tc.multi_multiplier("fire", ("grass", "ice_dragoon")) == 2.0  # ice_dragoon 未定义=1, 2*1=2
    # 真·双弱点：
    tc2 = TypeChart(matrix={"fire": {"grass": 2.0, "bug": 2.0}})
    assert tc2.multi_multiplier("fire", ("grass", "bug")) == 3.0


def test_multi_type_double_resist():
    """双抗 = 0.25"""
    tc = TypeChart(matrix={"fire": {"water": 0.5, "dragon": 0.5}})
    assert tc.multi_multiplier("fire", ("water", "dragon")) == 0.25


def test_multi_type_weak_and_resist():
    """一强一抗 = 1.0"""
    tc = TypeChart(matrix={"fire": {"grass": 2.0, "water": 0.5}})
    assert tc.multi_multiplier("fire", ("grass", "water")) == 1.0


def test_multi_type_one_neutral():
    """一个 1.0 一个 2.0 → 2.0"""
    tc = TypeChart(matrix={"fire": {"grass": 2.0}})
    assert tc.multi_multiplier("fire", ("grass", "normal")) == 2.0


def test_multi_type_single_def():
    """单属性防御直接返回。"""
    tc = TypeChart(matrix={"fire": {"grass": 2.0}})
    assert tc.multi_multiplier("fire", ("grass",)) == 2.0


def test_load_typechart_from_existing_file():
    """加载已存在的 rkrl/data/typechart.json。"""
    path = Path(__file__).parent.parent.parent / "rkrl" / "data" / "typechart.json"
    if not path.exists():
        # 兼容仓库根的 data/typechart.json
        path = Path(__file__).parent.parent.parent / "data" / "typechart.json"
    tc = load_typechart(path)
    # 验证关键格
    assert tc.single_multiplier("fire", "water") == 0.5
    assert tc.single_multiplier("water", "fire") == 2.0
    assert tc.single_multiplier("fire", "grass") == 2.0
    # 双弱点
    assert tc.multi_multiplier("fire", ("grass", "bug")) == 3.0


def test_typechart_has_18_types():
    path = Path(__file__).parent.parent.parent / "rkrl" / "data" / "typechart.json"
    tc = load_typechart(path)
    assert len(tc.matrix) == 18
