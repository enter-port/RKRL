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
# 触发 builtin_handlers 的 @register
from rkrl.core import builtin_handlers  # noqa: F401


# 应对映射：(应对方 tactic, 被应对方 tactic) → 是否应对
COUNTER_MAP = {
    ("attack",  "state"):   True,   # 攻 应对 状
    ("state",   "defense"): True,   # 状 应对 防
    ("defense", "attack"):  True,   # 防 应对 攻
}


def detect_counter(attacker_skill, defender_skill):
    """检测双方是否触发应对。

    Args:
        attacker_skill: P0 (side 0) 用的技能
        defender_skill: P1 (side 1) 用的技能

    Returns:
        0 / 1 / None：
        - 0: P0 应对 P1（P0 必先手 + 触发 on_counter）
        - 1: P1 应对 P0
        - None: 无应对
    """
    for (def_tactic, atk_tactic), _ in COUNTER_MAP.items():
        # P0 应对 P1：P0.tactic = def_tactic, P1.tactic = atk_tactic, P0.can_counter
        if (attacker_skill.tactic_class == def_tactic
                and defender_skill.tactic_class == atk_tactic
                and attacker_skill.can_counter):
            return 0
        # P1 应对 P0：P1.tactic = def_tactic, P0.tactic = atk_tactic, P1.can_counter
        if (defender_skill.tactic_class == def_tactic
                and attacker_skill.tactic_class == atk_tactic
                and defender_skill.can_counter):
            return 1
    return None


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

        # 注入聚能技能（确保每只精灵都可用）
        from rkrl.core.effects.energy import inject_gather_skill
        inject_gather_skill(self)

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

    def action_mask(self, side_idx: int):
        """返回该 side 的合法动作 mask（list[bool]，长度=ACTION_SPACE_SIZE）。"""
        mask = [False] * (config.MAX_SKILLS_PER_SPRITE + config.BAG_SIZE)
        side = self.state.sides[side_idx]
        active = side.active
        if active.fainted:
            return mask

        # 技能槽（含聚能）
        skill_ids = list(active.sprite.learnable_skills) + [self.gather_skill_id]
        for i, skill_id in enumerate(skill_ids):
            if i >= config.MAX_SKILLS_PER_SPRITE:
                break
            skill = self.skills.get(skill_id)
            if skill is None:
                continue
            # 能量够 或 用 hp_cost 替代
            if active.energy >= skill.energy_cost or skill.hp_cost > 0:
                mask[i] = True

        # 切换槽
        for i, sprite in enumerate(side.bag):
            if i == side.active_index:
                continue
            if not sprite.fainted:
                mask[config.MAX_SKILLS_PER_SPRITE + i] = True

        return mask

    # ===== 切换与力竭补位 =====

    def execute_switch(self, side_idx: int, target_index: int) -> None:
        """主动切换：触发 switch_out / switch_in 事件；清非 persistent buff。"""
        side = self.state.sides[side_idx]
        if target_index == side.active_index:
            raise ValueError(f"切换目标 {target_index} 是当前场上精灵")
        target_sprite = side.bag[target_index]
        if target_sprite.fainted:
            raise ValueError(f"切换目标 {target_index} 已力竭")

        # 标记本回合替换
        self.state.flags[f"side_{side_idx}_replaced_this_turn"] = True

        # switch_out
        ctx = EventContext(event=Event.ON_SWITCH_OUT, engine=self,
                          subject=side.active, side_index=side_idx)
        self.bus.fire(Event.ON_SWITCH_OUT, ctx)

        # 清非 persistent buff
        self._clear_buffs_on_switch(side.active)

        # 能力等级归零
        for k in side.active.stat_stages:
            side.active.stat_stages[k] = 0

        side.active_index = target_index

        # switch_in
        ctx_in = EventContext(event=Event.ON_SWITCH_IN, engine=self,
                             subject=side.active, side_index=side_idx)
        self.bus.fire(Event.ON_SWITCH_IN, ctx_in)

        self.state.log({"type": "switch", "side": side_idx, "to": target_index})

    def forced_replace(self, side_idx: int, target_index: int) -> None:
        """力竭补位：扣魔力值 + 切换。不触发主动切换的事件序列，
        但触发 on_faint + on_switch_in。"""
        side = self.state.sides[side_idx]
        target_sprite = side.bag[target_index]
        if target_sprite.fainted:
            raise ValueError(f"补位目标 {target_index} 已力竭")

        # 标记对方本回合击败了我方
        foe_idx = 1 - side_idx
        self.state.flags[f"side_{foe_idx}_defeated_foe_this_turn"] = True
        self.state.counters[f"side_{foe_idx}_total_kills"] = \
            self.state.counters.get(f"side_{foe_idx}_total_kills", 0) + 1
        # 对方 active 的 times_defeated_foe 计数
        foe_active = self.state.sides[foe_idx].active
        if foe_active:
            foe_active.times_defeated_foe += 1

        # 触发 on_faint（特性可改魔力值扣除量）
        ctx_faint = EventContext(
            event=Event.ON_FAINT, engine=self,
            subject=side.active, side_index=side_idx,
            payload={"magic_cost": 1},
        )
        self.bus.fire(Event.ON_FAINT, ctx_faint)
        cost = ctx_faint.payload.get("magic_cost", 1)
        side.magic_points = max(0, side.magic_points - cost)

        # 清非 persistent buff（力竭的精灵）
        self._clear_buffs_on_switch(side.active)

        # 上场
        side.active_index = target_index
        ctx_in = EventContext(event=Event.ON_SWITCH_IN, engine=self,
                             subject=side.active, side_index=side_idx)
        self.bus.fire(Event.ON_SWITCH_IN, ctx_in)

        self.state.log({"type": "faint_replace", "side": side_idx,
                       "to": target_index, "magic_cost": cost})

    def _clear_buffs_on_switch(self, sprite_rt) -> None:
        """切换时清掉 non-persistent buff。"""
        from rkrl.core.effects.buffs import clear_non_persistent
        clear_non_persistent(sprite_rt, self)

    # ===== 技能执行 =====

    def execute_skill(self, user_side: int, skill) -> bool:
        """执行一个技能。返回是否成功执行（False=能量不足或被打断）。

        流程：
        1. 检查能量
        2. 扣能量
        3. seen_skills 记录
        4. on_before_action
        5. 计算 displayed_power（on_display_power）
        6. 计算 stat_stage_buff
        7. 计算 stab、type_mult
        8. 计算 damage（on_damage_calc，可改 combo_count）
        9. 造成伤害
        10. on_after_damage（技能 effects 触发）
        11. on_after_hit（对手特性）
        """
        user = self.state.sides[user_side].active
        foe_side = 1 - user_side
        foe = self.state.sides[foe_side].active

        # 1. 能量检查
        if skill.energy_cost > 0 and user.energy < skill.energy_cost:
            # hp_cost 替代
            if skill.hp_cost > 0 and user.hp > skill.hp_cost:
                user.take_damage(skill.hp_cost)
            else:
                return False
        # 2. 扣能量
        if skill.energy_cost > 0:
            user.spend_energy(skill.energy_cost)

        # 3. seen_skills
        user.seen_skills.add(skill.id)
        # 计数器：本精灵使用技能次数
        user.skills_used_count += 1
        # 全局计数器
        self.state.counters[f"side_{user_side}_total_skills_used"] = \
            self.state.counters.get(f"side_{user_side}_total_skills_used", 0) + 1

        # 4. on_before_action
        ctx = EventContext(
            event=Event.ON_BEFORE_ACTION, engine=self,
            subject=user, target=foe, skill=skill, side_index=user_side,
        )
        self.bus.fire(Event.ON_BEFORE_ACTION, ctx)

        # 5. displayed_power（on_display_power）
        ctx.event = Event.ON_DISPLAY_POWER
        ctx.displayed_power = float(skill.power)
        self.bus.fire(Event.ON_DISPLAY_POWER, ctx)

        # 6-8. 伤害计算（仅 attack 类才造伤；defense/state 不一定）
        if skill.power > 0 and skill.damage_class != "status":
            atk, df = self._select_atk_df(user, foe, skill)
            atk_stage = user.stat_stages.get(self._stage_key_for(skill), 0)
            df_stage = foe.stat_stages.get(self._stage_key_for_def(skill), 0)
            from rkrl.core.formula import compute_stat_stage_buff, compute_damage, DamageInputs
            stage_buff = compute_stat_stage_buff(atk_stage, df_stage)
            stab = config.STAB_MULTIPLIER if skill.skill_type in user.sprite.types else 1.0
            type_mult = self.typechart.multi_multiplier(skill.skill_type, foe.sprite.types)
            # combo_count
            ctx.event = Event.ON_DAMAGE_CALC
            ctx.combo_count = 1
            self.bus.fire(Event.ON_DAMAGE_CALC, ctx)
            combo_count = ctx.combo_count if skill.combo_tag else 1

            inputs = DamageInputs(
                atk=atk, df=df, displayed_power=ctx.displayed_power,
                stat_stage_buff=stage_buff, stab=stab, type_mult=type_mult,
                weather_mod=self._weather_mod(skill),
                damage_reduction=ctx.damage_reduction,
                combo_count=int(combo_count),
            )
            damage = compute_damage(inputs)
            ctx.damage = damage
            # 9. 造成伤害
            foe.take_damage(damage)
            foe.times_attacked += 1  # 计数器
            self.state.log({"type": "damage", "from": user_side, "to": foe_side,
                           "amount": damage, "skill": skill.id})

        # 10. on_after_damage（技能的 effects 触发）
        ctx.event = Event.ON_AFTER_DAMAGE
        self._fire_skill_effects(skill, ctx, only_hook="on_after_damage")
        self.bus.fire(Event.ON_AFTER_DAMAGE, ctx)

        # 11. on_after_hit（对手特性）
        ctx_hit = EventContext(
            event=Event.ON_AFTER_HIT, engine=self,
            subject=foe, target=user, skill=skill, side_index=foe_side,
        )
        self.bus.fire(Event.ON_AFTER_HIT, ctx_hit)

        return True

    def _select_atk_df(self, user, foe, skill):
        """物理用 atk vs df；魔法用 matk vs mdf。"""
        if skill.damage_class == "physical":
            return user.stats.atk, foe.stats.df
        elif skill.damage_class == "magical":
            return user.stats.matk, foe.stats.mdf
        return 0, 1

    def _stage_key_for(self, skill):
        if skill.damage_class == "physical":
            return "atk"
        return "matk"

    def _stage_key_for_def(self, skill):
        if skill.damage_class == "physical":
            return "df"
        return "mdf"

    def _weather_mod(self, skill):
        """天气影响（默认 1.0；具体天气由 hook 改 ctx，目前简化）"""
        return 1.0

    def _fire_skill_effects(self, skill, ctx, only_hook: str) -> None:
        """触发技能的 EffectSpec 里 hook == only_hook 的效果。

        支持 _condition：effect.params._condition 不为空时，先评估再决定是否执行。
        """
        from rkrl.core.handlers import get_handler
        from rkrl.conditions import check_condition
        for eff in skill.effects:
            if eff.hook != only_hook:
                continue
            params = eff.params or {}
            # 条件检查
            cond = params.get("_condition") if isinstance(params, dict) else None
            if cond and not check_condition(cond, ctx):
                continue
            actual = get_handler(eff.handler_ref)
            inner = EventContext(
                event=ctx.event, engine=self,
                subject=ctx.subject, target=ctx.target, skill=ctx.skill,
                side_index=ctx.side_index,
                handler_params=params,
                handler_condition=eff.condition,
                displayed_power=ctx.displayed_power,
                damage=ctx.damage,
            )
            actual(inner)

    # ===== 回合循环 =====

    def resolve_turn(self, actions: list) -> None:
        """推进一回合。actions 是双方的动作列表（长度 2）。"""
        if self.state.ended:
            raise RuntimeError("battle already ended")

        # === TURN_START ===
        # 把 _this_turn flags 挪到 _last_turn，清空 _this_turn
        self.state.reset_turn_flags()
        ctx_ts = EventContext(event=Event.ON_TURN_START, engine=self,
                             payload={"turn": self.state.turn})
        self.bus.fire(Event.ON_TURN_START, ctx_ts)
        # buff/mark tick
        self._tick_all_buffs()
        self._tick_all_marks()

        # 记录出手顺序（用于 first_strike 条件）
        order = self.compute_action_order(actions)
        if len(order) >= 2:
            first_side = order[0].side
            self.state.flags[f"side_{first_side}_first_strike_this_turn"] = True

        # === ACTION_RESOLVE ===
        # 应对检测（仅当双方都技能时）
        skill_actions = [a for a in actions if a.kind == "skill"]
        counter_side = None
        if len(skill_actions) == 2:
            sk0 = self._get_active_skill(0, skill_actions[0].skill_index)
            sk1 = self._get_active_skill(1, skill_actions[1].skill_index)
            if sk0 is not None and sk1 is not None:
                counter_side = detect_counter(sk0, sk1)

        if counter_side is not None:
            # 应对成功：记录 flag
            self.state.flags[f"side_{counter_side}_counter_succeeded_this_turn"] = True
            # 应对方先手 + 触发 on_counter
            counter_action = skill_actions[counter_side]
            counter_skill = self._get_active_skill(counter_side, counter_action.skill_index)
            if counter_skill is not None:
                self._fire_counter_effects(counter_skill, counter_side)
            # 应对方先执行
            self._execute_action(counter_action)
            # 对方后执行（可能被 interrupt_target 中断）
            other_action = actions[1 - counter_side]
            if not self._was_interrupted(counter_skill):
                self._execute_action(other_action)
        else:
            for action in order:
                self._execute_action(action)

        # === 力竭检查 + 终止判定 ===
        # 记录本回合是否有力竭（用于 defeated_foe 条件）
        # 在 _check_termination 之前看 P0/P1 active 是否变化
        self._check_termination()

        # === TURN_END ===
        if not self.state.ended:
            ctx_te = EventContext(event=Event.ON_TURN_END, engine=self,
                                 payload={"turn": self.state.turn})
            self.bus.fire(Event.ON_TURN_END, ctx_te)
            self.state.turn += 1
            # 回合上限
            if self.state.turn >= config.TURN_LIMIT and not self.state.ended:
                self._terminate_by_turn_limit()

    def _execute_action(self, action) -> None:
        """执行单个动作（切换或技能）。"""
        if action.kind == "switch":
            self.execute_switch(side_idx=action.side, target_index=action.target_index)
        elif action.kind == "skill":
            skill = self._get_active_skill(action.side, action.skill_index)
            if skill is not None:
                self.execute_skill(user_side=action.side, skill=skill)

    def _fire_counter_effects(self, skill, counter_side: int) -> None:
        """触发技能的 on_counter effects。"""
        from rkrl.core.handlers import get_handler
        user = self.state.sides[counter_side].active
        foe = self.state.sides[1 - counter_side].active
        for eff in skill.effects:
            if eff.hook != "on_counter":
                continue
            actual = get_handler(eff.handler_ref)
            ctx = EventContext(
                event=Event.ON_AFTER_DAMAGE, engine=self,
                subject=user, target=foe, skill=skill, side_index=counter_side,
                handler_params=eff.params or {},
                handler_condition=eff.condition,
            )
            actual(ctx)

    def _was_interrupted(self, counter_skill) -> bool:
        """检查 counter_skill 的 on_counter effects 是否含 interrupt_target。"""
        if counter_skill is None:
            return False
        for eff in counter_skill.effects:
            if eff.hook == "on_counter" and eff.params and eff.params.get("interrupt_target"):
                return True
        return False

    def _tick_all_buffs(self) -> None:
        from rkrl.core.effects.buffs import tick_all
        tick_all(self)

    def _tick_all_marks(self) -> None:
        from rkrl.core.effects.marks import tick_all
        tick_all(self)

    def _check_termination(self) -> None:
        from rkrl.core.termination import check_termination
        check_termination(self)

    def _terminate_by_turn_limit(self) -> None:
        from rkrl.core.termination import terminate_by_turn_limit
        terminate_by_turn_limit(self)
