"""战斗引擎核心：状态机、出手顺序、应对、切换、伤害结算。"""
from __future__ import annotations

import random
from typing import Any

from rkrl import config
from rkrl.core.events import EventBus, Event, EventContext
from rkrl.core.formula import compute_stat
from rkrl.core.models import Ability, Sprite, Skill, BaseStats
from rkrl.core.runtime import BattleState, SideState, SpriteRuntime
from rkrl.core.typechart import TypeChart


class Battle:
    """一场战斗的引擎。无 IO，纯内存状态。"""

    def __init__(
        self,
        typechart: TypeChart,
        abilities: dict[str, Ability],
        skills: dict[str, Skill],
        side0_sprites: list[Sprite],
        side1_sprites: list[Sprite],
        side0_abilities: list[str] | None = None,
        side1_abilities: list[str] | None = None,
        side0_is_ai: bool = False,
        side1_is_ai: bool = True,
        seed: int | None = None,
        gather_skill_id: str = "sk_gather",
    ) -> None:
        self.typechart = typechart
        self.abilities = abilities
        self.skills = skills
        self.gather_skill_id = gather_skill_id
        self.bus = EventBus()

        # 构造 SpriteRuntime，应用特性 modifier
        p1 = self._build_side(side0_sprites, side0_abilities or [], side0_is_ai)
        p2 = self._build_side(side1_sprites, side1_abilities or [], side1_is_ai)

        self.state = BattleState(sides=(p1, p2), turn=0, seed=seed)

        # 初始化时为所有精灵算 stats 与 hp
        for side in self.state.sides:
            for sprite_rt in side.bag:
                self._compute_runtime_stats(sprite_rt)

        # 注册所有特性/buff/mark 的 hooks（暂时只特性）
        self._register_ability_hooks()

    def _build_side(
        self,
        sprites: list[Sprite],
        chosen_abilities: list[str],
        is_ai: bool,
    ) -> SideState:
        if len(sprites) != config.BAG_SIZE:
            raise ValueError(f"背包必须 {config.BAG_SIZE} 只精灵，实际 {len(sprites)}")
        bag = []
        for i, sprite in enumerate(sprites):
            ability_id = chosen_abilities[i] if i < len(chosen_abilities) else sprite.default_ability
            rt = SpriteRuntime(sprite=sprite, level=100)
            rt.ability_id = ability_id
            bag.append(rt)
        return SideState(bag=bag, active_index=0, magic_points=config.DEFAULT_MAGIC_POINTS, is_ai=is_ai)

    def _compute_runtime_stats(self, sprite_rt: SpriteRuntime) -> None:
        """对一只 SpriteRuntime 计算 stats 与 hp。"""
        sprite = sprite_rt.sprite
        iv = sprite_rt.iv
        nature = sprite.nature
        stats = BaseStats(
            hp=compute_stat("hp", sprite.base.hp, iv.hp, nature),
            atk=compute_stat("atk", sprite.base.atk, iv.atk, nature),
            matk=compute_stat("matk", sprite.base.matk, iv.matk, nature),
            df=compute_stat("df", sprite.base.df, iv.df, nature),
            mdf=compute_stat("mdf", sprite.base.mdf, iv.mdf, nature),
            spd=compute_stat("spd", sprite.base.spd, iv.spd, nature),
        )
        sprite_rt.stats = stats
        sprite_rt.hp = stats.hp

    def _register_ability_hooks(self) -> None:
        """注册双方所有特性、buff、mark 的 hooks 到 EventBus。"""
        # 特性
        for side_idx, side in enumerate(self.state.sides):
            for sprite_idx, sprite_rt in enumerate(side.bag):
                ability = self.abilities.get(sprite_rt.ability_id)
                if ability is None:
                    continue
                for hook in ability.hooks:
                    event = Event(hook.event)
                    handler = self._make_hook_handler(
                        event, hook.handler_ref, hook.priority,
                        hook.condition, hook.params,
                        subject_side=side_idx, subject_sprite_idx=sprite_idx,
                    )
                    self.bus.register(event, handler, priority=hook.priority)

    def _make_hook_handler(self, event, handler_ref, priority, condition, params,
                           subject_side, subject_sprite_idx):
        """生成一个闭包 handler，把上下文（subject/params/condition）塞进 EventContext。"""
        from rkrl.core.handlers import get_handler
        actual = get_handler(handler_ref)

        def handler(ctx: EventContext) -> None:
            # 仅当 subject 在场时触发（特性）
            side = self.state.sides[subject_side]
            if subject_sprite_idx != side.active_index:
                return
            # 注入参数
            ctx.handler_params = params or {}
            ctx.handler_condition = condition
            ctx.subject = side.active
            ctx.side_index = subject_side
            actual(ctx)

        return handler

    # ===== 出手顺序裁定 =====

    def compute_action_order(self, actions: list) -> list:
        """裁定双方动作顺序。actions 长度必须为 2（P0 + P1）。"""
        if len(actions) != 2:
            raise ValueError(f"compute_action_order 需要 2 个动作，实际 {len(actions)}")

        # Step 1: 主动切换永远最先
        switches = [a for a in actions if a.kind == "switch"]
        skills = [a for a in actions if a.kind == "skill"]

        if len(switches) == 2:
            # 双方都切：按速度裁定（同速随机）
            return self._order_switches_by_speed(switches)
        elif len(switches) == 1:
            # 切换先，技能后
            return [switches[0]] + self._order_by_priority_speed(skills, switches_first=False)
        else:
            # 双方都技能：按 priority/应对/速度裁定
            return self._order_by_priority_speed(skills, switches_first=False)

    def _order_switches_by_speed(self, switches: list) -> list:
        """两个切换按速度裁定。"""
        if len(switches) != 2:
            return switches
        s0 = switches[0]
        s1 = switches[1]
        spd0 = self._effective_speed(s0.side)
        spd1 = self._effective_speed(s1.side)
        if spd0 > spd1:
            return switches
        if spd1 > spd0:
            return list(reversed(switches))
        # 同速：随机
        if self.state.rng.random() < 0.5:
            return switches
        return list(reversed(switches))

    def _order_by_priority_speed(self, skills: list, switches_first: bool) -> list:
        """两个技能按 (priority, speed, random) 裁定。

        应对必先在专门函数处理；这里只处理 priority/speed/random。
        """
        if len(skills) == 0:
            return []
        if len(skills) == 1:
            return skills
        # 取 priority（动作对象可能没有 priority 字段，从 skill 取）
        def prio(a):
            if hasattr(a, "priority"):
                return a.priority
            if a.kind == "skill":
                sk = self._get_active_skill(a.side, a.skill_index)
                return sk.priority if sk else 0
            return 0
        def speed(a):
            return self._effective_speed(a.side)

        a0, a1 = skills
        p0, p1 = prio(a0), prio(a1)
        if p0 != p1:
            return [a0, a1] if p0 > p1 else [a1, a0]
        s0, s1 = speed(a0), speed(a1)
        if s0 != s1:
            return [a0, a1] if s0 > s1 else [a1, a0]
        # 同速：随机
        if self.state.rng.random() < 0.5:
            return [a0, a1]
        return [a1, a0]

    def _effective_speed(self, side_idx: int) -> int:
        """考虑能力等级与 modifier 的实际速度。"""
        sprite = self.state.sides[side_idx].active
        spd = sprite.stats.spd
        # 能力等级（±99 每层 ±10%；这里用 buff 形式而非 stat_stage 公式）
        # 简化：speed = base * (1 + 0.1*stage)
        stage = sprite.stat_stages.get("spd", 0)
        spd = spd * (1 + 0.1 * stage)
        # TODO: 应用 speed modifier（特性）
        return int(spd)

    def _get_active_skill(self, side_idx: int, skill_index: int):
        """获取场上精灵技能表里第 N 个技能（含聚能）。"""
        sprite = self.state.sides[side_idx].active
        skill_ids = list(sprite.sprite.learnable_skills) + [self.gather_skill_id]
        if skill_index >= len(skill_ids):
            return None
        return self.skills.get(skill_ids[skill_index])
