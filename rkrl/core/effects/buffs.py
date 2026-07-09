"""Buff/Debuff 系统（数据驱动）。"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from rkrl.core.events import Event, EventContext


@dataclass
class BuffInstance:
    """Buff 实例。具体效果由 hooks 注册到 EventBus。"""
    buff_id: str
    polarity: str  # "buff" / "debuff"
    layers: int = 1
    max_layers: int = 9
    persistent_on_switch: bool = False
    expires_in: int | None = None  # None = 永久；回合数
    hooks: tuple = field(default_factory=tuple)
    params: dict[str, Any] = field(default_factory=dict)


def clear_non_persistent(sprite_rt, battle) -> None:
    """清除精灵身上所有 persistent_on_switch=False 的 buff。"""
    to_remove = [
        bid for bid, buf in sprite_rt.active_buffs.items()
        if not getattr(buf, "persistent_on_switch", False)
    ]
    for bid in to_remove:
        buf = sprite_rt.active_buffs.pop(bid)
        ctx = EventContext(
            event=Event.ON_BUFF_REMOVED, engine=battle,
            subject=sprite_rt, payload={"buff_id": bid, "buff": buf},
        )
        battle.bus.fire(Event.ON_BUFF_REMOVED, ctx)


def tick_all(battle) -> None:
    """对所有精灵身上的 buff 触发 on_buff_tick + 减.expires_in。Task 23 完善。"""
    for side in battle.state.sides:
        for sprite_rt in side.bag:
            if sprite_rt.fainted:
                continue
            to_remove = []
            for bid, buf in list(sprite_rt.active_buffs.items()):
                # tick 事件
                ctx = EventContext(
                    event=Event.ON_BUFF_TICK, engine=battle,
                    subject=sprite_rt, payload={"buff_id": bid, "buff": buf},
                )
                battle.bus.fire(Event.ON_BUFF_TICK, ctx)
                # expires_in 递减
                if buf.expires_in is not None:
                    buf.expires_in -= 1
                    if buf.expires_in <= 0:
                        to_remove.append(bid)
            for bid in to_remove:
                buf = sprite_rt.active_buffs.pop(bid)
                ctx = EventContext(
                    event=Event.ON_BUFF_REMOVED, engine=battle,
                    subject=sprite_rt, payload={"buff_id": bid, "buff": buf},
                )
                battle.bus.fire(Event.ON_BUFF_REMOVED, ctx)
