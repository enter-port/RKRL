"""静态检查：core/ 目录里不能出现具体效果名（burn/blaze/flamethrower 等）。
防止未来添加机制时悄悄绕过事件系统污染引擎。
"""
import ast
from pathlib import Path

import pytest

# 不允许在 core/ 里出现这些字符串（小写）
BANNED_LITERALS = {
    "burn", "poison", "freeze", "blaze", "torrent", "overgrow",
    "flamethrower", "water_pulse", "thunderbolt", "ignis", "draco",
    "猛火", "燃烧", "中毒", "冰冻", "喷射火焰",
}


def _core_python_files():
    root = Path(__file__).parent.parent.parent / "rkrl" / "core"
    return list(root.rglob("*.py"))


@pytest.mark.parametrize("py_file", _core_python_files())
def test_no_specific_effects_in_core(py_file):
    """检查每个 core 文件里没有具体效果名。"""
    try:
        tree = ast.parse(py_file.read_text(encoding="utf-8"))
    except SyntaxError:
        pytest.fail(f"语法错误: {py_file}")

    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            val = node.value.lower()
            for banned in BANNED_LITERALS:
                if banned.lower() in val:
                    pytest.fail(
                        f"{py_file}: 硬编码了具体效果名 {node.value!r} (匹配 {banned!r})。\n"
                        f"core/ 必须保持纯净，所有具体效果由 data/ JSON + handlers 注册表驱动。"
                    )
