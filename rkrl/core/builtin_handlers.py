"""内置通用 handlers。所有具体效果（燃烧扣血、能力升降、印记施加等）都通过这些 handler 实现。
handler 是通用"动词"，参数（buff_id/mark_id/layers/mul 等）由数据 JSON 提供。
"""
from __future__ import annotations

from rkrl import config
from rkrl.core.handlers import register
from rkrl.core.events import EventContext, Event
from rkrl.core.effects.buffs import apply_buff
from rkrl.core.effects.marks import apply_mark


def _resolve_target(ctx: EventContext):
    """根据 params['target'] 解析目标精灵/side。
    'self' / 'foe' → 精灵；'self_side' / 'foe_side' → side_index。
    """
    target_kind = ctx.handler_params.get("target", "foe")
    if target_kind == "self":
        return ("sprite", ctx.subject, ctx.side_index)
    elif target_kind == "foe":
        return ("sprite", ctx.target, 1 - ctx.side_index)
    elif target_kind == "self_side":
        return ("side", None, ctx.side_index)
    elif target_kind == "foe_side":
        return ("side", None, 1 - ctx.side_index)
    return ("sprite", ctx.target, 1 - ctx.side_index)


@register("ef_apply_buff")
def ef_apply_buff(ctx: EventContext) -> None:
    """给目标上 buff。params: buff_id/target/layers/max_layers/polarity/persistent_on_switch/expires_in/hooks。"""
    p = ctx.handler_params
    kind, sprite, _ = _resolve_target(ctx)
    if kind != "sprite" or sprite is None:
        return
    apply_buff(
        battle=ctx.engine, sprite=sprite,
        buff_id=p["buff_id"], layers=p.get("layers", 1),
        max_layers=p.get("max_layers", config.CONFIG_MAX_BUFF_LAYERS),
        polarity=p.get("polarity", "debuff"),
        persistent_on_switch=p.get("persistent_on_switch", False),
        expires_in=p.get("expires_in"),
        hooks=tuple(p.get("hooks", ())),
    )


@register("ef_power_mul")
def ef_power_mul(ctx: EventContext) -> None:
    """显示威力乘倍率。"""
    ctx.displayed_power *= ctx.handler_params.get("mul", 1.0)
    ctx.mark_modified()


@register("ef_power_add")
def ef_power_add(ctx: EventContext) -> None:
    """显示威力加值。"""
    ctx.displayed_power += ctx.handler_params.get("add", 0.0)
    ctx.mark_modified()


@register("ef_damage_pct")
def ef_damage_pct(ctx: EventContext) -> None:
    """按目标 max_hp 百分比扣血。每层乘 layers（在 buff.hooks 触发时 ctx.payload 含 buff_id）。
    params: per_layer / of('max_hp')/ target
    """
    p = ctx.handler_params
    kind, sprite, _ = _resolve_target(ctx)
    if kind != "sprite" or sprite is None or sprite.stats is None:
        return
    # 找 buff layers
    buff_id = ctx.payload.get("buff_id") if ctx.payload else None
    layers = 1
    if buff_id and buff_id in sprite.active_buffs:
        layers = sprite.active_buffs[buff_id].layers
    per_layer = p.get("per_layer", 0.0)
    base = sprite.stats.hp if p.get("of", "max_hp") == "max_hp" else sprite.hp
    damage = int(base * per_layer * layers)
    sprite.take_damage(damage)


@register("ef_stat_stage_up")
def ef_stat_stage_up(ctx: EventContext) -> None:
    """能力等级提升/下降（stages 可正可负）。"""
    p = ctx.handler_params
    kind, sprite, _ = _resolve_target(ctx)
    if kind != "sprite" or sprite is None:
        return
    stat = p.get("stat", "atk")
    delta = p.get("stages", 1)
    cap = config.STAT_STAGE_MAX
    current = sprite.stat_stages.get(stat, 0)
    sprite.stat_stages[stat] = max(-cap, min(cap, current + delta))


@register("ef_apply_mark")
def ef_apply_mark(ctx: EventContext) -> None:
    """给一方施加印记。"""
    p = ctx.handler_params
    kind, _, side_idx = _resolve_target(ctx)
    if kind != "side":
        return
    apply_mark(
        battle=ctx.engine, side_idx=side_idx,
        mark_id=p["mark_id"], polarity=p["polarity"],
        applied_turn=ctx.engine.state.turn if ctx.engine else 0,
        expires_in=p.get("expires_in"),
        hooks=tuple(p.get("hooks", ())),
    )


@register("ef_remove_mark")
def ef_remove_mark(ctx: EventContext) -> None:
    """移除印记。params: which ('positive'/'negative'/'all')。"""
    p = ctx.handler_params
    kind, _, side_idx = _resolve_target(ctx)
    if kind != "side":
        return
    side = ctx.engine.state.sides[side_idx]
    which = p.get("which", "all")
    if which in ("positive", "all") and side.positive_mark:
        ctx.engine.bus.fire(Event.ON_MARK_REMOVED, EventContext(
            event=Event.ON_MARK_REMOVED, engine=ctx.engine,
            payload={"side": side_idx, "mark": side.positive_mark},
        ))
        side.positive_mark = None
    if which in ("negative", "all") and side.negative_mark:
        ctx.engine.bus.fire(Event.ON_MARK_REMOVED, EventContext(
            event=Event.ON_MARK_REMOVED, engine=ctx.engine,
            payload={"side": side_idx, "mark": side.negative_mark},
        ))
        side.negative_mark = None


@register("ef_interrupt_target")
def ef_interrupt_target(ctx: EventContext) -> None:
    """应对时标记打断对方。具体在 battle.resolve_turn 检测。"""
    # 仅作为标记，实际 interrupt 检测在 battle._was_interrupted
    pass


@register("ef_set_weather")
def ef_set_weather(ctx: EventContext) -> None:
    """设置天气。params: weather/turns。"""
    p = ctx.handler_params
    ctx.engine.state.weather = p.get("weather")
    ctx.engine.state.weather_turns = p.get("turns", 5)


@register("ef_heal_pct_max_hp")
def ef_heal_pct_max_hp(ctx: EventContext) -> None:
    """按 max_hp 百分比回血。"""
    pct = ctx.handler_params.get("pct", 0.0)
    kind, sprite, _ = _resolve_target(ctx)
    if kind != "sprite" or sprite is None or sprite.stats is None:
        # mark tick 时 subject 可能是 None；尝试用 subject
        sprite = ctx.subject
    if sprite is None or sprite.stats is None:
        return
    sprite.heal(int(sprite.stats.hp * pct))


@register("ef_set_damage_reduction")
def ef_set_damage_reduction(ctx: EventContext) -> None:
    """设置减伤（取最大值）。"""
    reduction = ctx.handler_params.get("reduction", 0.0)
    ctx.damage_reduction = max(ctx.damage_reduction, reduction)


@register("ef_noop")
def ef_noop(ctx: EventContext) -> None:
    """No-op handler，用于不需要副作用的占位。"""
    pass
