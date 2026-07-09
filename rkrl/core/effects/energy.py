"""能量系统与聚能技能。"""
from __future__ import annotations

from rkrl import config
from rkrl.core.events import Event, EventContext
from rkrl.core.handlers import register
from rkrl.core.models import EffectSpec, Skill


GATHER_SKILL_ID = "sk_gather"


def make_gather_skill() -> Skill:
    """聚能：state 类、status、energy_cost=0，效果是自身 +5 能量。"""
    return Skill(
        id=GATHER_SKILL_ID, name="聚能", skill_type="normal",
        damage_class="status", tactic_class="state",
        power=0, energy_cost=0,
        effects=(
            EffectSpec(
                hook="on_after_damage",
                handler_ref="ef_gather_energy",
                priority=0,
                condition=None,
                params={"gain": config.GATHER_ENERGY_GAIN},
            ),
        ),
    )


@register("ef_gather_energy")
def _gather_energy(ctx: EventContext) -> None:
    """聚能 handler：自身能量 +gain，上限由 modifier 决定。"""
    gain = ctx.handler_params.get("gain", config.GATHER_ENERGY_GAIN)
    # max 由 modifier 修饰；这里简化用 DEFAULT_ENERGY_MAX
    max_energy = config.DEFAULT_ENERGY_MAX
    ctx.subject.gain_energy(gain, max_energy)


def inject_gather_skill(battle) -> None:
    """把聚能注入 battle.skills。Battle.__init__ 调用。"""
    if GATHER_SKILL_ID not in battle.skills:
        battle.skills[GATHER_SKILL_ID] = make_gather_skill()
