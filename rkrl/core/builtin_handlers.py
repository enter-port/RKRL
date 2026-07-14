"""内置通用 handlers。所有具体效果（扣血、能力升降、印记施加等）都通过这些 handler 实现。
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


@register("ef_gain_energy")
def ef_gain_energy(ctx: EventContext) -> None:
    """回复能量。params: gain (int, 默认 0), target ('self'/'foe')。"""
    gain = int(ctx.handler_params.get("gain", 0))
    kind, sprite, _ = _resolve_target(ctx)
    if kind != "sprite" or sprite is None:
        return
    max_energy = config.DEFAULT_ENERGY_MAX
    sprite.gain_energy(gain, max_energy)


@register("ef_lose_energy")
def ef_lose_energy(ctx: EventContext) -> None:
    """扣除能量（不低于 0）。params: lose (int), target。"""
    lose = int(ctx.handler_params.get("lose", 0))
    kind, sprite, _ = _resolve_target(ctx)
    if kind != "sprite" or sprite is None:
        return
    sprite.energy = max(0, sprite.energy - lose)


@register("ef_stat_pct")
def ef_stat_pct(ctx: EventContext) -> None:
    """按百分比临时修改能力（v1 简化：直接调整 stat_stages 模拟）。

    洛克王国的"速度-30"通常指能力等级 -3 层（每层 -10%）。
    params: stat ('atk'/'matk'/'df'/'mdf'/'spd'), pct (int, 正/负),
            target ('self'/'foe')。

    实现：pct / 10 作为 stat_stages 增量（封顶 ±99）。
    """
    p = ctx.handler_params
    kind, sprite, _ = _resolve_target(ctx)
    if kind != "sprite" or sprite is None:
        return
    stat = p.get("stat", "atk")
    pct = int(p.get("pct", 0))
    stages_delta = pct // 10  # 30% → 3 层
    cap = config.STAT_STAGE_MAX
    current = sprite.stat_stages.get(stat, 0)
    sprite.stat_stages[stat] = max(-cap, min(cap, current + stages_delta))


@register("ef_combo_count_set")
def ef_combo_count_set(ctx: EventContext) -> None:
    """设置连击次数（用于"N连击"技能）。params: count (int)。"""
    count = int(ctx.handler_params.get("count", 1))
    ctx.combo_count = max(ctx.combo_count, count)
    ctx.mark_modified()


@register("ef_counter_interrupt")
def ef_counter_interrupt(ctx: EventContext) -> None:
    """应对时打断对方技能（实际由 battle._was_interrupted 检测）。"""
    pass


@register("ef_counter_power_mul")
def ef_counter_power_mul(ctx: EventContext) -> None:
    """应对时把本次技能威力乘倍率。params: mul (float)。"""
    mul = float(ctx.handler_params.get("mul", 1.0))
    ctx.displayed_power *= mul
    ctx.mark_modified()


@register("ef_counter_power_add")
def ef_counter_power_add(ctx: EventContext) -> None:
    """应对时把本次技能威力加值。params: add (float)。"""
    add = float(ctx.handler_params.get("add", 0.0))
    ctx.displayed_power += add
    ctx.mark_modified()


@register("ef_global_energy_cost_up")
def ef_global_energy_cost_up(ctx: EventContext) -> None:
    """让目标所有技能能耗+N（v1 简化为直接扣 N 点能量）。

    params: amount (int), target ('self'/'foe')。
    """
    amount = int(ctx.handler_params.get("amount", 0))
    kind, sprite, _ = _resolve_target(ctx)
    if kind != "sprite" or sprite is None:
        return
    sprite.energy = max(0, sprite.energy - amount)


@register("ef_dispel_marks")
def ef_dispel_marks(ctx: EventContext) -> None:
    """驱散目标方所有印记。params: which ('positive'/'negative'/'all', 默认 'all'),
    target ('foe_side'/'self_side')。
    """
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


@register("ef_steal_energy")
def ef_steal_energy(ctx: EventContext) -> None:
    """偷取目标能量：自己+N，对手-N。params: amount, target ('foe')。"""
    amount = int(ctx.handler_params.get("amount", 0))
    kind, sprite, _ = _resolve_target(ctx)
    if kind != "sprite" or sprite is None:
        return
    sprite.energy = max(0, sprite.energy - amount)
    if ctx.subject is not None:
        ctx.subject.gain_energy(amount, config.DEFAULT_ENERGY_MAX)


# ====== 动态值 handlers ======

@register("ef_dynamic_power_from_foe_energy_cost")
def ef_dynamic_power_from_foe_energy_cost(ctx: EventContext) -> None:
    """本技能威力 = 对手技能总能耗 × multiplier。

    params: multiplier (float, 默认 1.0)。
    """
    multiplier = float(ctx.handler_params.get("multiplier", 1.0))
    if ctx.engine is None or ctx.target is None:
        return
    foe = ctx.target
    # 计算对手 active 精灵所有技能能耗之和
    total_cost = 0
    for sid in foe.sprite.learnable_skills:
        skill = ctx.engine.skills.get(sid)
        if skill:
            total_cost += skill.energy_cost
    # 加上聚能
    gather = ctx.engine.skills.get(ctx.engine.gather_skill_id)
    if gather:
        total_cost += gather.energy_cost
    ctx.displayed_power = total_cost * multiplier
    ctx.mark_modified()


@register("ef_dynamic_layers_from_foe_marks")
def ef_dynamic_layers_from_foe_marks(ctx: EventContext) -> None:
    """获得层数 = 对手印记层数（v1 简化：用对手印记的 _layers 元数据）。

    params: buff_id, target, multiplier (float, 默认 1)。
    """
    p = ctx.handler_params
    if ctx.engine is None or ctx.target is None:
        return
    foe_side_idx = _foe_side_index(ctx)
    foe_side = ctx.engine.state.sides[foe_side_idx]
    # 取对手所有印记的层数之和
    total = 0
    for mk in (foe_side.positive_mark, foe_side.negative_mark):
        if mk and mk.params:
            total += int(mk.params.get("_layers", 1))
    multiplier = float(p.get("multiplier", 1.0))
    layers = max(1, int(total * multiplier))
    # 施加 buff（必须显式提供 buff_id）
    buff_id = p.get("buff_id", "")
    if not buff_id:
        return
    target_kind = p.get("target", "foe")
    from rkrl.core.effects.buffs import apply_buff
    kind, sprite, _ = _resolve_target(ctx)
    if sprite is None:
        return
    apply_buff(
        battle=ctx.engine, sprite=sprite,
        buff_id=buff_id, layers=layers,
        max_layers=config.CONFIG_MAX_BUFF_LAYERS,
        polarity="debuff", persistent_on_switch=False,
        expires_in=None, hooks=(),
    )


@register("ef_double_foe_buff_layers")
def ef_double_foe_buff_layers(ctx: EventContext) -> None:
    """使目标身上指定 buff 的层数翻倍。

    params: buff_id (str, 默认所有), target ('foe')。
    """
    p = ctx.handler_params
    kind, sprite, _ = _resolve_target(ctx)
    if kind != "sprite" or sprite is None:
        return
    buff_id = p.get("buff_id")
    if buff_id:
        if buff_id in sprite.active_buffs:
            buf = sprite.active_buffs[buff_id]
            buf.layers = min(buf.layers * 2, buf.max_layers)
    else:
        # 翻倍所有 debuff
        for buf in sprite.active_buffs.values():
            if getattr(buf, "polarity", "") == "debuff":
                buf.layers = min(buf.layers * 2, getattr(buf, "max_layers", 99))


@register("ef_hp_ratio_swap")
def ef_hp_ratio_swap(ctx: EventContext) -> None:
    """与对手交换 HP 比例（按 hp/max_hp）。

    params: 无（target 固定为 foe）。
    """
    if ctx.engine is None or ctx.subject is None or ctx.target is None:
        return
    self_sp = ctx.subject
    foe_sp = ctx.target
    if self_sp.stats is None or foe_sp.stats is None:
        return
    self_ratio = self_sp.hp / self_sp.stats.hp if self_sp.stats.hp else 0
    foe_ratio = foe_sp.hp / foe_sp.stats.hp if foe_sp.stats.hp else 0
    self_sp.hp = max(0, min(int(foe_ratio * self_sp.stats.hp), self_sp.stats.hp))
    foe_sp.hp = max(0, min(int(self_ratio * foe_sp.stats.hp), foe_sp.stats.hp))


@register("ef_buff_swap")
def ef_buff_swap(ctx: EventContext) -> None:
    """与对手交换所有 buff/debuff（active_buffs 整体互换）。"""
    if ctx.subject is None or ctx.target is None:
        return
    ctx.subject.active_buffs, ctx.target.active_buffs = \
        ctx.target.active_buffs, ctx.subject.active_buffs


@register("ef_double_self_combo")
def ef_double_self_combo(ctx: EventContext) -> None:
    """本次技能连击数翻倍（用于"应对时连击翻倍"）。"""
    ctx.combo_count = max(1, ctx.combo_count * 2)
    ctx.mark_modified()


@register("ef_set_fixed_energy_cost")
def ef_set_fixed_energy_cost(ctx: EventContext) -> None:
    """设置本技能能耗为固定值（v1：仅在 ctx 标记，不实际生效）。

    params: cost (int)。
    """
    # v1 简化：作为 metadata 记录
    ctx.payload["_fixed_energy_cost"] = ctx.handler_params.get("cost", 0)


# ====== 复杂条件的辅助函数 ======

def _foe_side_index(ctx: EventContext) -> int:
    """根据 ctx.side_index 返回对手的 side_index。"""
    if ctx.side_index in (0, 1):
        return 1 - ctx.side_index
    return 1


# ====== Phase 2: 永久累积 / 驱散 / 转化 / 交换 ======

@register("ef_permanent_skill_modifier")
def ef_permanent_skill_modifier(ctx: EventContext) -> None:
    """本技能永久修改某个属性（每次使用累加）。

    params:
      target_attr: 'power' / 'energy_cost' / 'combo'
      delta: int (可正可负)
      trigger: 'per_use' (默认) - 每次使用累加
    """
    p = ctx.handler_params
    if ctx.skill is None or ctx.subject is None:
        return
    target_attr = p.get("target_attr", "power")
    delta = int(p.get("delta", 0))
    state_key = {"power": "power_bonus", "energy_cost": "energy_cost_bonus",
                 "combo": "combo_bonus"}.get(target_attr, "_custom." + target_attr)
    state = ctx.subject.get_skill_state(ctx.skill.id)
    if state_key.startswith("_custom."):
        custom_key = state_key.replace("_custom.", "")
        state["_custom"][custom_key] = state["_custom"].get(custom_key, 0) + delta
    else:
        state[state_key] = state.get(state_key, 0) + delta


@register("ef_apply_permanent_bonuses")
def ef_apply_permanent_bonuses(ctx: EventContext) -> None:
    """在 on_display_power / on_damage_calc / on_before_action 时把永久累积应用上。

    params: target_attr ('power' / 'combo' / 'energy_cost')
    """
    p = ctx.handler_params
    if ctx.skill is None or ctx.subject is None:
        return
    target_attr = p.get("target_attr", "power")
    state = ctx.subject.get_skill_state(ctx.skill.id)
    if target_attr == "power":
        ctx.displayed_power += state.get("power_bonus", 0)
        ctx.mark_modified()
    elif target_attr == "combo":
        ctx.combo_count = max(1, ctx.combo_count + state.get("combo_bonus", 0))
        ctx.mark_modified()


@register("ef_dispel_buffs_by_polarity")
def ef_dispel_buffs_by_polarity(ctx: EventContext) -> None:
    """驱散指定 polarity 的 buff。

    params: target ('self'/'foe'), polarity ('buff'/'debuff'/'all'),
            layers (int|None, 默认 None=全部)
    """
    p = ctx.handler_params
    kind, sprite, _ = _resolve_target(ctx)
    if kind != "sprite" or sprite is None:
        return
    polarity = p.get("polarity", "all")
    layers_to_remove = p.get("layers")
    to_remove = []
    for bid, buf in sprite.active_buffs.items():
        buf_pol = getattr(buf, "polarity", "")
        if polarity == "all" or buf_pol == polarity:
            if layers_to_remove is not None:
                # 只驱散指定层数
                buf.layers -= layers_to_remove
                if buf.layers <= 0:
                    to_remove.append(bid)
            else:
                to_remove.append(bid)
    for bid in to_remove:
        sprite.active_buffs.pop(bid, None)


@register("ef_convert_buffs")
def ef_convert_buffs(ctx: EventContext) -> None:
    """把目标身上指定 polarity 的 buff 全部转化为指定 buff。

    params: target, source_polarity, dest_buff_id, dest_layers_per_source (int, 默认 1)
    """
    p = ctx.handler_params
    kind, sprite, _ = _resolve_target(ctx)
    if kind != "sprite" or sprite is None:
        return
    src_pol = p.get("source_polarity", "buff")
    dest_buff = p.get("dest_buff_id", "")
    if not dest_buff:
        return  # 必须显式提供 dest_buff_id
    ratio = int(p.get("dest_layers_per_source", 1))
    # 计数 source buff 总层数
    total_src = 0
    to_remove = []
    for bid, buf in sprite.active_buffs.items():
        if getattr(buf, "polarity", "") == src_pol:
            total_src += getattr(buf, "layers", 1)
            to_remove.append(bid)
    for bid in to_remove:
        sprite.active_buffs.pop(bid, None)
    # 施加 dest buff
    if total_src > 0:
        from rkrl.core.effects.buffs import apply_buff
        apply_buff(battle=ctx.engine, sprite=sprite,
                   buff_id=dest_buff, layers=total_src * ratio,
                   max_layers=config.CONFIG_MAX_BUFF_LAYERS,
                   polarity="debuff", persistent_on_switch=False,
                   expires_in=None, hooks=())


@register("ef_swap_skill_slots")
def ef_swap_skill_slots(ctx: EventContext) -> None:
    """交换两侧技能位置（v1 stub：记为 metadata，不实际生效）。"""
    ctx.payload["_swap_skill_slots"] = True


@register("ef_swap_skills")
def ef_swap_skills(ctx: EventContext) -> None:
    """与敌方交换携带的技能（v1 stub：记为 metadata）。"""
    ctx.payload["_swap_skills"] = True


@register("ef_set_skill_type_to_weather")
def ef_set_skill_type_to_weather(ctx: EventContext) -> None:
    """把本技能属性改为当前天气对应属性（v1 stub：仅记录）。"""
    if ctx.engine is None:
        return
    ctx.payload["_skill_type_follows_weather"] = ctx.engine.state.weather


@register("ef_power_bonus_on_self_hp_threshold")
def ef_power_bonus_on_self_hp_threshold(ctx: EventContext) -> None:
    """自己 HP 满足阈值条件时威力+N。

    params: pct (float), direction ('above'/'below'), bonus (float)
    """
    p = ctx.handler_params
    if ctx.subject is None or ctx.subject.stats is None:
        return
    pct = float(p.get("pct", 0.0))
    direction = p.get("direction", "above")
    bonus = float(p.get("bonus", 0))
    hp_ratio = ctx.subject.hp / ctx.subject.stats.hp if ctx.subject.stats.hp else 0
    if (direction == "above" and hp_ratio > pct) or \
       (direction == "below" and hp_ratio < pct):
        ctx.displayed_power += bonus
        ctx.mark_modified()


@register("ef_power_bonus_per_missing_hp")
def ef_power_bonus_per_missing_hp(ctx: EventContext) -> None:
    """每失去 step_pct% HP，威力±bonus。

    params: target ('self'/'foe'), step_pct (float, 默认 0.05),
            bonus (int, 可正可负)
    """
    p = ctx.handler_params
    kind, sprite, _ = _resolve_target(ctx)
    if kind != "sprite" or sprite is None or sprite.stats is None:
        return
    step = float(p.get("step_pct", 0.05))
    bonus = int(p.get("bonus", 0))
    missing_pct = 1.0 - (sprite.hp / sprite.stats.hp) if sprite.stats.hp else 0
    steps = int(missing_pct / step)
    ctx.displayed_power += bonus * steps
    ctx.mark_modified()


@register("ef_power_bonus_per_foe_fainted")
def ef_power_bonus_per_foe_fainted(ctx: EventContext) -> None:
    """敌方每有 1 只力竭精灵，威力+N。

    params: bonus (int)
    """
    p = ctx.handler_params
    if ctx.engine is None:
        return
    foe_idx = _foe_side_index(ctx)
    fainted_count = sum(1 for s in ctx.engine.state.sides[foe_idx].bag if s.fainted)
    bonus = int(p.get("bonus", 0))
    ctx.displayed_power += bonus * fainted_count
    ctx.mark_modified()


@register("ef_power_bonus_per_foe_buff_layer")
def ef_power_bonus_per_foe_buff_layer(ctx: EventContext) -> None:
    """敌方每有 1 层指定 buff，威力+N（或能耗-X）。

    params: buff_id (str|None, None=所有 debuff), bonus (int),
            target_attr ('power'/'energy_cost')
    """
    p = ctx.handler_params
    if ctx.target is None:
        return
    buff_id = p.get("buff_id")
    bonus = int(p.get("bonus", 0))
    target_attr = p.get("target_attr", "power")
    if buff_id:
        layers = ctx.target.active_buffs.get(buff_id).layers if buff_id in ctx.target.active_buffs else 0
    else:
        layers = sum(getattr(b, "layers", 1) for b in ctx.target.active_buffs.values()
                     if getattr(b, "polarity", "") == "debuff")
    if target_attr == "power":
        ctx.displayed_power += bonus * layers
        ctx.mark_modified()


@register("ef_power_bonus_per_foe_energy")
def ef_power_bonus_per_foe_energy(ctx: EventContext) -> None:
    """敌方每有 1 能量，威力+N（可正可负）。

    params: bonus (int)
    """
    p = ctx.handler_params
    if ctx.target is None:
        return
    bonus = int(p.get("bonus", 0))
    ctx.displayed_power += bonus * ctx.target.energy
    ctx.mark_modified()


@register("ef_set_hp_to_one_if_lethal")
def ef_set_hp_to_one_if_lethal(ctx: EventContext) -> None:
    """本回合受到致命伤害时保留 1 HP（v1 stub：在 ctx 标记）。"""
    ctx.payload["_retain_1_hp_on_lethal"] = True


@register("ef_consume_all_hp")
def ef_consume_all_hp(ctx: EventContext) -> None:
    """使用后消耗全部生命（HP 归 1，保留 1 HP 防力竭判定）。"""
    if ctx.subject is not None:
        ctx.subject.hp = 1


@register("ef_transfer_buff_to_foe")
def ef_transfer_buff_to_foe(ctx: EventContext) -> None:
    """把自己的指定 buff 转移给对手。

    params: buff_id (str|None, None=所有 buff/debuff)
    """
    p = ctx.handler_params
    if ctx.subject is None or ctx.target is None:
        return
    buff_id = p.get("buff_id")
    if buff_id:
        if buff_id in ctx.subject.active_buffs:
            buf = ctx.subject.active_buffs.pop(buff_id)
            ctx.target.active_buffs[buff_id] = buf
    else:
        # 转移所有 buff
        ctx.target.active_buffs.update(ctx.subject.active_buffs)
        ctx.subject.active_buffs.clear()


@register("ef_rally")
def ef_rally(ctx: EventContext) -> None:
    """返场（v1 stub：记为 metadata）。"""
    target_side = ctx.handler_params.get("target", "self")
    ctx.payload[f"_rally_{target_side}"] = True


@register("ef_next_attack_bonus")
def ef_next_attack_bonus(ctx: EventContext) -> None:
    """下次攻击技能威力+N（v1 stub：在 state flags 标记）。"""
    if ctx.engine is None or ctx.side_index not in (0, 1):
        return
    bonus = ctx.handler_params.get("bonus", 0)
    mul = ctx.handler_params.get("mul", 1.0)
    state_key = f"side_{ctx.side_index}_next_attack_bonus"
    ctx.engine.state.flags[state_key] = {"bonus": bonus, "mul": mul}


@register("ef_inflict_buff_self_cute")
def ef_inflict_buff_self_cute(ctx: EventContext) -> None:
    """自己获得萌化状态（特殊：附加属性加成）。

    params: buff_id (str, 必填), stat ('spd'/'atk'/...), pct (int)
    """
    p = ctx.handler_params
    if ctx.subject is None:
        return
    buff_id = p.get("buff_id", "")
    if not buff_id:
        return
    from rkrl.core.effects.buffs import apply_buff
    apply_buff(battle=ctx.engine, sprite=ctx.subject,
               buff_id=buff_id, layers=1, max_layers=99,
               polarity="buff", persistent_on_switch=False,
               expires_in=None, hooks=())
    stat = p.get("stat", "spd")
    pct = int(p.get("pct", 0))
    if pct:
        # 通过 stat_stages 模拟（每层 10%）
        stages_delta = pct // 10
        cap = config.STAT_STAGE_MAX
        current = ctx.subject.stat_stages.get(stat, 0)
        ctx.subject.stat_stages[stat] = max(-cap, min(cap, current + stages_delta))


@register("ef_dispel_self_buffs")
def ef_dispel_self_buffs(ctx: EventContext) -> None:
    """驱散自己的增益。"""
    if ctx.subject is None:
        return
    to_remove = [bid for bid, buf in ctx.subject.active_buffs.items()
                 if getattr(buf, "polarity", "") == "buff"]
    for bid in to_remove:
        ctx.subject.active_buffs.pop(bid, None)


@register("ef_dispel_self_debuffs")
def ef_dispel_self_debuffs(ctx: EventContext) -> None:
    """驱散自己的减益。"""
    if ctx.subject is None:
        return
    to_remove = [bid for bid, buf in ctx.subject.active_buffs.items()
                 if getattr(buf, "polarity", "") == "debuff"]
    for bid in to_remove:
        ctx.subject.active_buffs.pop(bid, None)


@register("ef_dispel_both_marks")
def ef_dispel_both_marks(ctx: EventContext) -> None:
    """驱散双方所有印记（包含正面和负面）。"""
    if ctx.engine is None:
        return
    for side_idx in (0, 1):
        side = ctx.engine.state.sides[side_idx]
        side.positive_mark = None
        side.negative_mark = None


@register("ef_inflict_buff_per_dispeled_mark")
def ef_inflict_buff_per_dispeled_mark(ctx: EventContext) -> None:
    """驱散敌方印记，每驱散 1 层敌方获得 N 层指定 buff。

    params: buff_id, layers_per_mark_layer (int)
    """
    p = ctx.handler_params
    if ctx.engine is None:
        return
    foe_idx = _foe_side_index(ctx)
    side = ctx.engine.state.sides[foe_idx]
    total_layers = 0
    for mk in (side.positive_mark, side.negative_mark):
        if mk and mk.params:
            total_layers += int(mk.params.get("_layers", 1))
    side.positive_mark = None
    side.negative_mark = None
    if total_layers > 0 and ctx.target is not None:
        from rkrl.core.effects.buffs import apply_buff
        buff_id = p.get("buff_id", "")
        if not buff_id:
            return
        ratio = int(p.get("layers_per_mark_layer", 1))
        apply_buff(battle=ctx.engine, sprite=ctx.target,
                   buff_id=buff_id, layers=total_layers * ratio,
                   max_layers=config.CONFIG_MAX_BUFF_LAYERS,
                   polarity="debuff", persistent_on_switch=False,
                   expires_in=None, hooks=())


@register("ef_team_buff_inflict")
def ef_team_buff_inflict(ctx: EventContext) -> None:
    """给场下每个精灵施加 buff。

    params: buff_id (str, 必填), layers
    """
    p = ctx.handler_params
    if ctx.engine is None or ctx.subject is None:
        return
    buff_id = p.get("buff_id", "")
    if not buff_id:
        return
    layers = int(p.get("layers", 1))
    side_idx = ctx.side_index if ctx.side_index in (0, 1) else 0
    side = ctx.engine.state.sides[side_idx]
    from rkrl.core.effects.buffs import apply_buff
    for sprite in side.bag:
        if not sprite.fainted:
            apply_buff(battle=ctx.engine, sprite=sprite,
                       buff_id=buff_id, layers=layers,
                       max_layers=config.CONFIG_MAX_BUFF_LAYERS,
                       polarity="buff", persistent_on_switch=False,
                       expires_in=None, hooks=())


@register("ef_combo_count_add")
def ef_combo_count_add(ctx: EventContext) -> None:
    """连击数 +N（直接加，非永久）。"""
    add = int(ctx.handler_params.get("add", 0))
    ctx.combo_count = max(1, ctx.combo_count + add)
    ctx.mark_modified()


@register("ef_weight_based_power")
def ef_weight_based_power(ctx: EventContext) -> None:
    """根据双方体重差给威力加成（v1 stub：精灵无体重字段，记 metadata）。"""
    p = ctx.handler_params
    direction = p.get("direction", "foe_higher")  # foe_higher / foe_lower / diff
    bonus_per_unit = float(p.get("bonus_per_unit", 0))
    # v1 无体重数据，记 metadata
    ctx.payload["_weight_based_power"] = {
        "direction": direction, "bonus_per_unit": bonus_per_unit,
    }


@register("ef_mark_skill_used")
def ef_mark_skill_used(ctx: EventContext) -> None:
    """标记使用了本技能（用于"每次使用后" trigger）。

    v1: 自动在 execute_skill 末尾调用 use_count += 1。
    """
    if ctx.subject is None or ctx.skill is None:
        return
    state = ctx.subject.get_skill_state(ctx.skill.id)
    state["use_count"] = state.get("use_count", 0) + 1


@register("ef_foe_regen_reversal")
def ef_foe_regen_reversal(ctx: EventContext) -> None:
    """若敌方本回合回复生命，改为失去 2 倍（v1 stub：仅记 metadata）。"""
    ctx.payload["_foe_regen_reversal"] = True


@register("ef_use_count_state")
def ef_use_count_state(ctx: EventContext) -> None:
    """v1 通用 use_count 标记（不实际改变数值）。"""
    p = ctx.handler_params
    if ctx.subject is None or ctx.skill is None:
        return
    state = ctx.subject.get_skill_state(ctx.skill.id)
    key = p.get("key", "_custom_counter")
    delta = int(p.get("delta", 1))
    state["_custom"][key] = state["_custom"].get(key, 0) + delta


@register("ef_inflict_dizzy")
def ef_inflict_dizzy(ctx: EventContext) -> None:
    """眩晕敌方 N 回合（v1 stub：用 stat_stages 模拟速度大降）。"""
    p = ctx.handler_params
    turns = int(p.get("turns", 1))
    kind, sprite, _ = _resolve_target(ctx)
    if sprite is None:
        return
    # v1: 速度 -10 层（满降）
    current = sprite.stat_stages.get("spd", 0)
    sprite.stat_stages["spd"] = max(-99, current - 10)


@register("ef_consume_all_energy")
def ef_consume_all_energy(ctx: EventContext) -> None:
    """使用时消耗所有能量。配合 ef_power_bonus_per_foe_energy 的 mode=consume_self_energy 使用。"""
    if ctx.subject is None:
        return
    # 将消耗的能量数存到 payload，供 ON_DISPLAY_POWER 阶段的 power_bonus handler 读取
    consumed = ctx.subject.energy
    ctx.subject.energy = 0
    if ctx.payload is not None:
        ctx.payload["_consumed_energy"] = consumed


@register("ef_trigger_buff_tick")
def ef_trigger_buff_tick(ctx: EventContext) -> None:
    """触发 1 次指定 buff 的 ticks（如 DoT 类 debuff 伤害）。
    params: buff_id, target。
    v1: 直接按通用 DoT 公式（每层 1/8 max_hp）触发一次。
    """
    p = ctx.handler_params
    kind, sprite, _ = _resolve_target(ctx)
    if kind != "sprite" or sprite is None or sprite.stats is None:
        return
    buff_id = p.get("buff_id", "")
    if not buff_id or buff_id not in sprite.active_buffs:
        return
    layers = sprite.active_buffs[buff_id].layers
    # 标准 DoT 公式：每层 1/8 max_hp
    damage = int(sprite.stats.hp / 8 * layers)
    sprite.take_damage(damage)
