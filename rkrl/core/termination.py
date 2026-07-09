"""终止条件与判胜。"""
from __future__ import annotations

from rkrl import config
from rkrl.core.events import Event, EventContext


def check_termination(battle) -> None:
    """检测对战是否结束：
    - 任一方魔力值归零 → 另一方胜
    - 任一方全部精灵力竭 → 另一方胜
    """
    if battle.state.ended:
        return
    p0 = battle.state.sides[0]
    p1 = battle.state.sides[1]

    p0_lost = p0.magic_points <= 0 or not p0.has_alive_sprite()
    p1_lost = p1.magic_points <= 0 or not p1.has_alive_sprite()

    if p0_lost and p1_lost:
        battle.state.ended = True
        battle.state.winner = None  # 平局
    elif p0_lost:
        battle.state.ended = True
        battle.state.winner = 1
    elif p1_lost:
        battle.state.ended = True
        battle.state.winner = 0

    if battle.state.ended:
        ctx = EventContext(
            event=Event.ON_BATTLE_END, engine=battle,
            payload={"winner": battle.state.winner},
        )
        battle.bus.fire(Event.ON_BATTLE_END, ctx)


def terminate_by_turn_limit(battle) -> None:
    """回合到上限：按场上精灵 HP 比例判胜。"""
    if battle.state.ended:
        return
    p0 = battle.state.sides[0].active
    p1 = battle.state.sides[1].active
    p0_ratio = p0.hp / p0.stats.hp if p0.stats.hp > 0 else 0
    p1_ratio = p1.hp / p1.stats.hp if p1.stats.hp > 0 else 0
    if p0_ratio > p1_ratio:
        winner = 0
    elif p1_ratio > p0_ratio:
        winner = 1
    else:
        winner = None  # 平局
    battle.state.ended = True
    battle.state.winner = winner
    ctx = EventContext(
        event=Event.ON_BATTLE_END, engine=battle,
        payload={"winner": winner, "reason": "turn_limit"},
    )
    battle.bus.fire(Event.ON_BATTLE_END, ctx)
