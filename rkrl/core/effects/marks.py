"""印记系统。

数据驱动：MarkInstance 是数据；具体效果由 hooks 里的 handler 实现。
引擎提供：apply（同极性顶替）、tick（每回合触发 on_mark_tick）。
印记挂在 SideState 上，切换精灵不消失。
"""
from __future__ import annotations

from rkrl.core.events import Event, EventContext
from rkrl.core.handlers import get_handler
from rkrl.core.runtime import MarkInstance


def apply_mark(
    battle, side_idx: int, mark_id: str, polarity: str,
    applied_turn: int, expires_in: int | None, hooks: tuple,
    params: dict | None = None,
) -> MarkInstance:
    """对一方应用印记。同极性已有 → 触发旧印记的 ON_MARK_REMOVED 后顶替。"""
    side = battle.state.sides[side_idx]
    new_mark = MarkInstance(
        mark_id=mark_id, polarity=polarity, applied_turn=applied_turn,
        expires_in=expires_in,
        params={**(params or {}), "hooks": hooks},
    )

    if polarity == "positive":
        old = side.positive_mark
        if old is not None:
            ctx = EventContext(
                event=Event.ON_MARK_REMOVED, engine=battle,
                payload={"side": side_idx, "mark": old},
            )
            battle.bus.fire(Event.ON_MARK_REMOVED, ctx)
        side.positive_mark = new_mark
    elif polarity == "negative":
        old = side.negative_mark
        if old is not None:
            ctx = EventContext(
                event=Event.ON_MARK_REMOVED, engine=battle,
                payload={"side": side_idx, "mark": old},
            )
            battle.bus.fire(Event.ON_MARK_REMOVED, ctx)
        side.negative_mark = new_mark
    else:
        raise ValueError(f"非法 polarity {polarity!r}")

    ctx_in = EventContext(
        event=Event.ON_MARK_APPLIED, engine=battle,
        payload={"side": side_idx, "mark": new_mark},
    )
    battle.bus.fire(Event.ON_MARK_APPLIED, ctx_in)
    return new_mark


def tick_marks_for_side(battle, side_idx: int) -> None:
    """触发一方 positive + negative 印记的 on_mark_tick。"""
    side = battle.state.sides[side_idx]
    for polarity, mark in (("positive", side.positive_mark),
                            ("negative", side.negative_mark)):
        if mark is None:
            continue
        hooks = mark.params.get("hooks", ())
        ctx = EventContext(
            event=Event.ON_MARK_TICK, engine=battle,
            payload={"side": side_idx, "mark": mark, "polarity": polarity},
            side_index=side_idx,
        )
        for hook in hooks:
            # hook 结构: (event_name, handler_ref, params) 或更长短形式
            if not isinstance(hook, tuple) or len(hook) < 2:
                continue
            hook_event = hook[0]
            handler_ref = hook[1]
            hook_params = hook[2] if len(hook) > 2 else {}
            if hook_event != "on_mark_tick":
                continue
            try:
                fn = get_handler(handler_ref)
            except KeyError:
                continue
            ctx.handler_params = hook_params or {}
            fn(ctx)
        # 全局 on_mark_tick
        battle.bus.fire(Event.ON_MARK_TICK, ctx)
        # 过期处理
        if mark.expires_in is not None:
            mark.expires_in -= 1
            if mark.expires_in <= 0:
                if polarity == "positive":
                    side.positive_mark = None
                else:
                    side.negative_mark = None
                ctx_rem = EventContext(
                    event=Event.ON_MARK_REMOVED, engine=battle,
                    payload={"side": side_idx, "mark": mark, "polarity": polarity},
                    side_index=side_idx,
                )
                battle.bus.fire(Event.ON_MARK_REMOVED, ctx_rem)


def tick_all(battle) -> None:
    """TURN_START 时对双方印记 tick。"""
    for side_idx in (0, 1):
        tick_marks_for_side(battle, side_idx)
