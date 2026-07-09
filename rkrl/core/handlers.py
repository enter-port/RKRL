"""Handler 注册表。所有效果 handler 通过 @register 注册，数据 JSON 通过字符串引用。"""
from __future__ import annotations

from typing import Callable, Dict

from rkrl.core.events import EventContext

HandlerFn = Callable[[EventContext], None]

# 全局注册表
HANDLERS: Dict[str, HandlerFn] = {}


def register(name: str) -> Callable[[HandlerFn], HandlerFn]:
    """装饰器：注册一个 handler。重复注册抛 ValueError。"""
    def deco(fn: HandlerFn) -> HandlerFn:
        if name in HANDLERS:
            raise ValueError(f"handler {name!r} 已注册")
        HANDLERS[name] = fn
        return fn
    return deco


def get_handler(name: str) -> HandlerFn:
    """按 id 查 handler。未找到抛 KeyError。"""
    if name not in HANDLERS:
        raise KeyError(f"handler {name!r} 未注册")
    return HANDLERS[name]
