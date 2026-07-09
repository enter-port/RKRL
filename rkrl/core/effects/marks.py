"""印记系统（数据驱动）。"""
from __future__ import annotations

from rkrl.core.events import Event, EventContext


def tick_all(battle) -> None:
    """对所有方的印记触发 on_mark_tick + expires_in 递减。"""
    for side_idx, side in enumerate(battle.state.sides):
        for polarity, mark in (("positive", side.positive_mark),
                               ("negative", side.negative_mark)):
            if mark is None:
                continue
            ctx = EventContext(
                event=Event.ON_MARK_TICK, engine=battle,
                payload={"mark": mark, "polarity": polarity},
                side_index=side_idx,
            )
            battle.bus.fire(Event.ON_MARK_TICK, ctx)
            if mark.expires_in is not None:
                mark.expires_in -= 1
                if mark.expires_in <= 0:
                    # 移除
                    if polarity == "positive":
                        side.positive_mark = None
                    else:
                        side.negative_mark = None
                    ctx_rem = EventContext(
                        event=Event.ON_MARK_REMOVED, engine=battle,
                        payload={"mark": mark, "polarity": polarity},
                        side_index=side_idx,
                    )
                    battle.bus.fire(Event.ON_MARK_REMOVED, ctx_rem)
