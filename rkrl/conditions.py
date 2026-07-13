"""条件评估系统：检查 effect 是否应该执行。

支持简单条件（foe_has_freeze 等）和组合条件（AND/OR/NOT）。
被 battle._fire_skill_effects 在执行 effect 前调用。
"""
from __future__ import annotations

from typing import Any

from rkrl.core.events import EventContext


def check_condition(cond: dict | None, ctx: EventContext) -> bool:
    """检查条件是否满足。cond=None 或 {} 视为无条件（总是执行）。"""
    if not cond:
        return True

    # 组合条件
    if "and" in cond:
        return all(check_condition(c, ctx) for c in cond["and"])
    if "or" in cond:
        return any(check_condition(c, ctx) for c in cond["or"])
    if "not" in cond:
        return not check_condition(cond["not"], ctx)

    # 单条件：取第一个键作为条件类型
    cond_type = cond.get("type") or cond.get("kind")
    if cond_type is None and len(cond) == 1:
        cond_type = next(iter(cond.keys()))

    if cond_type is None:
        return True

    return _evaluate_single(cond_type, cond, ctx)


def _evaluate_single(cond_type: str, cond: dict, ctx: EventContext) -> bool:
    """评估单个条件。返回 True 表示允许执行。"""
    engine = ctx.engine
    if engine is None:
        return False

    state = engine.state
    subject = ctx.subject
    # target 默认是对手
    foe_idx = 1 - (ctx.side_index if ctx.side_index >= 0 else 0)
    foe = state.sides[foe_idx].active if foe_idx in (0, 1) else None

    if cond_type == "foe_replaced_this_turn":
        return bool(state.flags.get(f"side_{foe_idx}_replaced_this_turn", False)) if foe else False

    if cond_type == "foe_has_freeze":
        if foe is None:
            return False
        return "buf_freeze" in foe.active_buffs

    if cond_type == "foe_has_buff":
        if foe is None:
            return False
        buff_id = cond.get("buff_id", "")
        return buff_id in foe.active_buffs

    if cond_type == "foe_has_mark":
        if foe is None:
            return False
        mk_id = cond.get("mark_id", "")
        side = state.sides[foe_idx]
        return (side.positive_mark and side.positive_mark.mark_id == mk_id) or \
               (side.negative_mark and side.negative_mark.mark_id == mk_id)

    if cond_type == "foe_energy_zero":
        return foe is not None and foe.energy == 0

    if cond_type == "foe_energy_lte":
        n = cond.get("n", 0)
        return foe is not None and foe.energy <= n

    if cond_type == "foe_energy_gte":
        n = cond.get("n", 0)
        return foe is not None and foe.energy >= n

    if cond_type == "self_hp_below":
        pct = cond.get("pct", 0.0)
        if subject is None or subject.stats is None or subject.stats.hp == 0:
            return False
        return subject.hp / subject.stats.hp < pct

    if cond_type == "self_hp_above":
        pct = cond.get("pct", 0.0)
        if subject is None or subject.stats is None or subject.stats.hp == 0:
            return False
        return subject.hp / subject.stats.hp > pct

    if cond_type == "foe_hp_below":
        pct = cond.get("pct", 0.0)
        if foe is None or foe.stats is None or foe.stats.hp == 0:
            return False
        return foe.hp / foe.stats.hp < pct

    if cond_type == "first_strike":
        # 上次行动是否先手（subject 先于 foe）
        return bool(state.flags.get(f"side_{ctx.side_index}_first_strike_last_turn", False))

    if cond_type == "after_strike":
        return not check_condition({"type": "first_strike"}, ctx)

    if cond_type == "counter_succeeded_last_turn":
        return bool(state.flags.get(f"side_{ctx.side_index}_counter_succeeded_last_turn", False))

    if cond_type == "used_state_skill_last_turn":
        return bool(state.flags.get(f"side_{ctx.side_index}_used_state_skill_last_turn", False))

    if cond_type == "not_defended":
        # 本次攻击未被防御或技能应对（简化：本回合对方未成功应对）
        foe_counter = state.flags.get(f"side_{foe_idx}_counter_succeeded_this_turn", False)
        return not foe_counter

    if cond_type == "defeated_foe":
        # 本回合击败过对方精灵
        return bool(state.flags.get(f"side_{ctx.side_index}_defeated_foe_this_turn", False))

    if cond_type == "foe_hp_full":
        if foe is None or foe.stats is None or foe.stats.hp == 0:
            return False
        return foe.hp >= foe.stats.hp

    if cond_type == "self_energy_zero":
        return subject is not None and subject.energy == 0

    if cond_type == "self_energy_lte":
        n = cond.get("n", 0)
        return subject is not None and subject.energy <= n

    if cond_type == "weather_is":
        return state.weather == cond.get("weather")

    if cond_type == "always":
        return True

    # === Phase 2 扩展条件 ===
    if cond_type == "self_hp_above_pct":
        pct = cond.get("pct", 0.0)
        if subject is None or subject.stats is None or subject.stats.hp == 0:
            return False
        return subject.hp / subject.stats.hp > pct

    if cond_type == "self_has_buff":
        if subject is None:
            return False
        return any(getattr(b, "polarity", "") == "buff"
                   for b in subject.active_buffs.values())

    if cond_type == "self_has_debuff":
        if subject is None:
            return False
        return any(getattr(b, "polarity", "") == "debuff"
                   for b in subject.active_buffs.values())

    if cond_type == "foe_has_debuff":
        if foe is None:
            return False
        return any(getattr(b, "polarity", "") == "debuff"
                   for b in foe.active_buffs.values())

    if cond_type == "foe_fainted_count_gte":
        n = cond.get("n", 1)
        if foe_idx not in (0, 1):
            return False
        return sum(1 for s in state.sides[foe_idx].bag if s.fainted) >= n

    if cond_type == "foe_no_skill_damage_last_turn":
        return not state.flags.get(f"side_{foe_idx}_dealt_skill_damage_last_turn", False)

    if cond_type == "has_keyword_tag":
        if subject is None:
            return False
        tag = cond.get("tag", "")
        if not tag:
            return False
        for sid in subject.sprite.learnable_skills:
            sk = engine.skills.get(sid)
            if sk:
                for eff in sk.effects:
                    if eff.params and eff.params.get("_keyword_tag") == tag:
                        return True
        return False

    # 未识别条件：保守返回 False（不执行）
    return False
