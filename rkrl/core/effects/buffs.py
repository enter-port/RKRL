"""Buff/Debuff 系统（数据驱动）。"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from rkrl import config
from rkrl.core.events import Event, EventContext
from rkrl.core.handlers import get_handler


@dataclass
class BuffInstance:
    """Buff 实例。具体效果由 hooks 注册到 EventBus。"""
    buff_id: str
    polarity: str  # "buff" / "debuff"
    layers: int = 1
    max_layers: int = config.CONFIG_MAX_BUFF_LAYERS
    persistent_on_switch: bool = False
    expires_in: int | None = None  # None = 永久；回合数
    hooks: tuple = field(default_factory=tuple)
    params: dict[str, Any] = field(default_factory=dict)


def apply_buff(
    battle,
    sprite,
    buff_id: str,
    layers: int = 1,
    max_layers: int = config.CONFIG_MAX_BUFF_LAYERS,
    polarity: str = "debuff",
    persistent_on_switch: bool = False,
    expires_in: int | None = None,
    hooks: tuple = (),
    params: dict[str, Any] | None = None,
) -> BuffInstance:
    """对精灵施加 buff：若已存在则叠层（受 max_layers 限制）；否则新建。"""
    if buff_id in sprite.active_buffs:
        buf = sprite.active_buffs[buff_id]
        buf.layers = min(buf.layers + layers, max_layers)
    else:
        buf = BuffInstance(
            buff_id=buff_id,
            polarity=polarity,
            layers=min(layers, max_layers),
            max_layers=max_layers,
            persistent_on_switch=persistent_on_switch,
            expires_in=expires_in,
            hooks=hooks,
            params=params or {},
        )
        sprite.active_buffs[buff_id] = buf

    # 触发 on_buff_applied
    ctx = EventContext(
        event=Event.ON_BUFF_APPLIED, engine=battle,
        subject=sprite, payload={"buff_id": buff_id, "buff": buf},
    )
    battle.bus.fire(Event.ON_BUFF_APPLIED, ctx)
    return buf


def tick_buff(battle, sprite) -> None:
    """对精灵身上所有 buff 触发 on_buff_tick + 减 expires_in。"""
    to_remove = []
    for bid, buf in list(sprite.active_buffs.items()):
        # 触发该 buff 注册的 hook handlers
        for hook in buf.hooks:
            # hook 结构: (event_name, handler_ref, params) 或 4 元组带 priority
            if isinstance(hook, tuple):
                event_name = hook[0]
                handler_ref = hook[1]
                hook_params = hook[2] if len(hook) > 2 else {}
                if event_name == "on_buff_tick":
                    actual = get_handler(handler_ref)
                    ctx = EventContext(
                        event=Event.ON_BUFF_TICK, engine=battle,
                        subject=sprite, payload={"buff_id": bid, "buff": buf},
                        handler_params=hook_params or {},
                    )
                    actual(ctx)
        # 全局 on_buff_tick
        ctx_global = EventContext(
            event=Event.ON_BUFF_TICK, engine=battle,
            subject=sprite, payload={"buff_id": bid, "buff": buf},
        )
        battle.bus.fire(Event.ON_BUFF_TICK, ctx_global)
        # expires_in 递减
        if buf.expires_in is not None:
            buf.expires_in -= 1
            if buf.expires_in <= 0:
                to_remove.append(bid)
    for bid in to_remove:
        buf = sprite.active_buffs.pop(bid)
        ctx = EventContext(
            event=Event.ON_BUFF_REMOVED, engine=battle,
            subject=sprite, payload={"buff_id": bid, "buff": buf},
        )
        battle.bus.fire(Event.ON_BUFF_REMOVED, ctx)


def clear_non_persistent(sprite, battle) -> None:
    """清除精灵身上所有 persistent_on_switch=False 的 buff。"""
    to_remove = [
        bid for bid, buf in sprite.active_buffs.items()
        if not getattr(buf, "persistent_on_switch", False)
    ]
    for bid in to_remove:
        buf = sprite.active_buffs.pop(bid)
        ctx = EventContext(
            event=Event.ON_BUFF_REMOVED, engine=battle,
            subject=sprite, payload={"buff_id": bid, "buff": buf},
        )
        battle.bus.fire(Event.ON_BUFF_REMOVED, ctx)


def tick_all(battle) -> None:
    """对所有精灵身上的 buff 触发 tick。"""
    for side in battle.state.sides:
        for sprite_rt in side.bag:
            if sprite_rt.fainted:
                continue
            tick_buff(battle, sprite_rt)
