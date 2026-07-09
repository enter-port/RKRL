"""事件系统：Event 枚举 + EventContext + EventBus。"""
from __future__ import annotations

import itertools
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, TYPE_CHECKING

if TYPE_CHECKING:
    from rkrl.core.battle import Battle


class Event(str, Enum):
    ON_BATTLE_START = "on_battle_start"
    ON_TURN_START = "on_turn_start"
    ON_BEFORE_ACTION = "on_before_action"
    ON_DISPLAY_POWER = "on_display_power"
    ON_DAMAGE_CALC = "on_damage_calc"
    ON_AFTER_DAMAGE = "on_after_damage"
    ON_AFTER_HIT = "on_after_hit"
    ON_BUFF_APPLIED = "on_buff_applied"
    ON_BUFF_TICK = "on_buff_tick"
    ON_BUFF_REMOVED = "on_buff_removed"
    ON_MARK_APPLIED = "on_mark_applied"
    ON_MARK_TICK = "on_mark_tick"
    ON_MARK_REMOVED = "on_mark_removed"
    ON_SWITCH_IN = "on_switch_in"
    ON_SWITCH_OUT = "on_switch_out"
    ON_FAINT = "on_faint"
    ON_TURN_END = "on_turn_end"
    ON_BATTLE_END = "on_battle_end"


@dataclass
class EventContext:
    """事件上下文。handler 通过修改 ctx 字段产生副作用。"""
    event: Event
    engine: "Battle | None"
    payload: dict[str, Any] = field(default_factory=dict)
    # 通用字段（不同事件使用不同字段，handler 自行约定）
    subject: Any = None     # 通常是触发方 SpriteRuntime
    target: Any = None      # 通常是目标方 SpriteRuntime
    skill: Any = None       # 当前技能（若相关）
    side_index: int = -1    # 哪一方触发
    # 派生字段（用于伤害计算）
    displayed_power: float = 0.0
    damage: int = 0
    combo_count: int = 1
    damage_reduction: float = 0.0
    # handler 元信息（由 EventBus 注入）
    handler_params: dict[str, Any] = field(default_factory=dict)
    handler_condition: dict[str, Any] | None = None
    # 标记是否被修改（debug 用）
    modified: bool = False

    def mark_modified(self) -> None:
        self.modified = True

    def check_condition(self, cond: dict[str, Any] | None) -> bool:
        """简化条件检查。具体条件规则由 handler 自行实现。"""
        if cond is None:
            return True
        # 默认通过；详细条件检查放在 handler 里
        return True


_HOOK_ID_COUNTER = itertools.count()


@dataclass
class HookHandle:
    """register 返回的句柄，用于 unregister。"""
    id: int
    event: Event
    handler: Callable[["EventContext"], None]


class EventBus:
    """事件总线：按 Event 注册 handler，按 priority 降序触发。"""
    def __init__(self) -> None:
        self._hooks: dict[Event, list[tuple[int, int, Callable]]] = {}
        # value: (hook_id, priority, handler)

    def register(self, event: Event, handler: Callable[[EventContext], None],
                 priority: int = 0) -> HookHandle:
        hook_id = next(_HOOK_ID_COUNTER)
        self._hooks.setdefault(event, []).append((hook_id, priority, handler))
        # 按 priority 降序排序
        self._hooks[event].sort(key=lambda x: -x[1])
        return HookHandle(id=hook_id, event=event, handler=handler)

    def unregister(self, handle: HookHandle) -> None:
        if handle.event in self._hooks:
            self._hooks[handle.event] = [
                t for t in self._hooks[handle.event] if t[0] != handle.id
            ]

    def fire(self, event: Event, ctx: EventContext) -> None:
        ctx.event = event
        for _, _, handler in self._hooks.get(event, []):
            handler(ctx)
