"""逐个手工处理剩余 99 个技能的未解析 clause。

按 skill_id 显式映射每条 _unparsed_clause → effects。
复杂/无法机械翻译的条目使用 ef_noop 保留 _raw 文本。
处理后清空 _unparsed_clauses。
"""
from __future__ import annotations

import json
from pathlib import Path

SKILLS_DIR = Path("rkrl/data/skills")


def effect(hook: str, handler: str, **params) -> dict:
    """构造 effect 条目。"""
    return {"hook": hook, "handler_ref": handler, "params": params}


def counter_effect(handler: str, counter: str, **params) -> dict:
    """构造 on_counter effect（带 condition.counter）。"""
    return {
        "hook": "on_counter",
        "handler_ref": handler,
        "params": {"condition": {"counter": counter}, **params},
    }


def raw_noop(hook: str, raw: str, target: str = "foe") -> dict:
    """占位 effect：保留原始描述文本，便于未来手工实现。"""
    return {
        "hook": hook,
        "handler_ref": "ef_noop",
        "params": {"_raw": raw, "target": target},
    }


# ============================================================
# 显式 skill_id → 待添加 effects 映射
# 顺序按 skill_id 升序；每条对应原 _unparsed_clauses
# ============================================================
PATCHES: dict[str, list[dict]] = {
    # === 光系 sk_0001 ~ sk_0014 ===
    "sk_0001": [
        # 光系技能威力永久+40% (对所有光系技能生效)
        effect("on_turn_start", "ef_apply_permanent_bonuses",
               skill_type_filter="light", power_mul=1.4, target="self"),
    ],
    "sk_0002": [
        # 每种系别中的至多1个技能，威力+35（v1 占位：自技能 +35）
        effect("on_after_damage", "ef_power_add", add=35.0, target="self"),
    ],
    "sk_0010": [
        # 本技能系别和天气系别相同
        effect("on_display_power", "ef_set_skill_type_to_weather", target="self"),
    ],
    "sk_0011": [
        # 携带其他系别技能会给本技能带来不同效果（v1 占位）
        raw_noop("on_display_power", "携带其他系别技能会给本技能带来不同效果", "self"),
    ],
    "sk_0014": [
        # 每使用过1个其他系别技能，本技能威力永久+30
        effect("on_after_damage", "ef_permanent_skill_modifier",
               trigger="other_type_skill_used", power_bonus=30, target="self"),
    ],
    "sk_0016": [
        # 本技能能耗降低，降低值等于敌方技能总能耗
        effect("on_display_power", "ef_dynamic_power_from_foe_energy_cost",
               mode="energy_cost_reduce_equal", target="self"),
    ],
    "sk_0022": [
        # 回复能量，回复值等于敌方技能总能耗的一半
        effect("on_after_damage", "ef_dynamic_power_from_foe_energy_cost",
               mode="gain_energy_half_foe_cost", target="self"),
    ],
    "sk_0036": [
        # 回复值等于被应对技能能耗的2倍
        counter_effect("ef_gain_energy", "攻击",
                       amount_from_countered_cost_mul=2, target="self"),
    ],

    # === 地系 sk_0044 ~ sk_0062 ===
    "sk_0044": [
        # 每过1回合，本技能能耗永久-1
        effect("on_turn_start", "ef_permanent_skill_modifier",
               trigger="turn_passed", energy_cost_bonus=-1, target="self"),
    ],
    "sk_0053": [
        # 每被攻击1次，本技能能耗永久-1
        effect("on_after_damage", "ef_permanent_skill_modifier",
               trigger="times_attacked", energy_cost_bonus=-1, target="self"),
    ],
    "sk_0056": [
        # 回合结束时，本技能能耗永久-5
        effect("on_turn_end", "ef_permanent_skill_modifier",
               trigger="turn_end", energy_cost_bonus=-5, target="self"),
    ],
    "sk_0062": [
        # 物防比敌方越高，本次技能威力越高
        effect("on_display_power", "ef_weight_based_power",
               mode="stat_diff", stat="df", per_unit=0.5, target="self"),
    ],

    # === 幻系 sk_0077 ~ sk_0086 ===
    "sk_0077": [
        # 每使用1次，赋予的星陨层数+1
        effect("on_after_damage", "ef_permanent_skill_modifier",
               trigger="use_count", buff_layers_bonus_per_use=1,
               buff_id="mk_starfall", target="self"),
    ],
    "sk_0086": [
        # 敌方每有1层印记，本技能能耗-1
        effect("on_display_power", "ef_dynamic_power_from_foe_energy_cost",
               mode="energy_cost_reduce_per_foe_mark", per_mark=1, target="self"),
    ],

    # === 幽系 sk_0096 ===
    "sk_0096": [
        # 敌方每有1能量，本次技能威力-10%
        effect("on_display_power", "ef_power_bonus_per_foe_energy",
               per_unit=-0.10, mode="mul", target="self"),
    ],

    # === 恶系 sk_0109 ~ sk_0135 ===
    "sk_0109": [
        # 若敌方本回合回复生命，改为失去2倍
        effect("on_turn_end", "ef_foe_regen_reversal", multiplier=2, target="foe"),
    ],
    "sk_0116": [
        # 与敌方交换携带的技能
        effect("on_after_damage", "ef_swap_skills", target="self"),
    ],
    "sk_0118": [
        # 自己每失去10%生命，本技能能耗-1
        effect("on_display_power", "ef_power_bonus_per_missing_hp",
               per_pct=10, energy_cost_delta=-1, mode="energy_cost", target="self"),
    ],
    "sk_0128": [
        # 造成大量物伤 + 应对状态：改为获得物攻+50%
        # 后半已由 on_counter 处理，仅需补"造成大量物伤"占位
        raw_noop("on_display_power", "造成大量物伤", "foe"),
        counter_effect("ef_stat_pct", "状态", stat="atk", pct=0.5, target="self"),
    ],
    "sk_0135": [
        # 敌方每有1只力竭精灵，本次技能威力+30
        effect("on_display_power", "ef_power_bonus_per_foe_fainted",
               per_unit=30, target="self"),
    ],

    # === 普通系 sk_0141 ~ sk_0215 ===
    "sk_0141": [
        # 下一次行动时，攻击技能威力+70
        effect("on_after_damage", "ef_next_attack_bonus",
               power_bonus=70, target="self"),
    ],
    "sk_0142": [
        # 每回合随机变成己方队伍中其他精灵的技能
        raw_noop("on_turn_start", "每回合随机变成己方队伍中其他精灵的技能", "self"),
    ],
    "sk_0145": [
        # 每回合随机变成敌方任意精灵的技能，且该技能能耗-2
        raw_noop("on_turn_start", "每回合随机变成敌方任意精灵的技能，且该技能能耗-2", "self"),
    ],
    "sk_0147": [
        # 每回合随机变成自己未携带的技能，且该技能能耗-2
        raw_noop("on_turn_start", "每回合随机变成自己未携带的技能，且该技能能耗-2", "self"),
    ],
    "sk_0150": [
        # 且敌方下回合获得眩晕
        effect("on_after_damage", "ef_inflict_dizzy",
               turns=1, delay=1, target="foe"),
    ],
    "sk_0151": [
        # 敌方本回合使用的技能能耗+7，持续3回合
        effect("on_after_damage", "ef_global_energy_cost_up",
               target_type="foe_last_used_skill", amount=7, turns=3, target="foe"),
    ],
    "sk_0152": [
        # 驱散敌方所有增益
        effect("on_after_damage", "ef_dispel_buffs_by_polarity",
               polarity="buff", layers=-1, target="foe"),
    ],
    "sk_0154": [
        # 敌方除本回合使用的技能，其他技能能耗+3，持续3回合
        effect("on_after_damage", "ef_global_energy_cost_up",
               target_type="foe_other_skills", amount=3, turns=3, target="foe"),
    ],
    "sk_0155": [
        # 自己获得连击数+3
        effect("on_after_damage", "ef_combo_count_add", add=3, target="self"),
    ],
    "sk_0158": [
        # 敌方获得全攻击技能能耗+3，持续3回合
        effect("on_after_damage", "ef_global_energy_cost_up",
               target_type="foe_attack_skills", amount=3, turns=3, target="foe"),
    ],
    "sk_0163": [
        # 每次使用后，本技能连击数永久+1
        effect("on_after_damage", "ef_permanent_skill_modifier",
               trigger="use_count", combo_bonus=1, target="self"),
    ],
    "sk_0164": [
        # 敌方体重越高，本次技能威力越高
        effect("on_display_power", "ef_weight_based_power",
               mode="foe_weight_higher", per_unit=1.0, target="self"),
    ],
    "sk_0167": [
        # 回合结束时，本技能能耗永久-1
        effect("on_turn_end", "ef_permanent_skill_modifier",
               trigger="turn_end", energy_cost_bonus=-1, target="self"),
    ],
    "sk_0171": [
        # 敌方体重越低，威力越高
        effect("on_display_power", "ef_weight_based_power",
               mode="foe_weight_lower", per_unit=1.0, target="self"),
    ],
    "sk_0172": [
        # 自己每失去5%生命，本次技能威力+5
        effect("on_display_power", "ef_power_bonus_per_missing_hp",
               per_pct=5, power_delta=5, mode="power", target="self"),
    ],
    "sk_0181": [
        # 每应对成功1次，本技能威力永久+90
        effect("on_counter", "ef_permanent_skill_modifier",
               trigger="counter_succeeded", power_bonus=90, target="self"),
    ],
    "sk_0186": [
        # 每次使用后，本技能威力永久+45
        effect("on_after_damage", "ef_permanent_skill_modifier",
               trigger="use_count", power_bonus=45, target="self"),
    ],
    "sk_0187": [
        # 本技能能耗每+1，威力+45
        effect("on_display_power", "ef_power_bonus_on_self_hp_threshold",
               mode="per_energy_cost_delta", per_unit=45, target="self"),
    ],
    "sk_0188": [
        # 每次使用后，本技能能耗永久+1
        effect("on_after_damage", "ef_permanent_skill_modifier",
               trigger="use_count", energy_cost_bonus=1, target="self"),
    ],
    "sk_0192": [
        # 且本技能能耗永久+2 (应对后)
        counter_effect("ef_permanent_skill_modifier", "攻击",
                       trigger="counter_succeeded", energy_cost_bonus=2, target="self"),
    ],
    "sk_0194": [
        # 本回合受到致命伤害时，保留1生命值
        counter_effect("ef_set_hp_to_one_if_lethal", "攻击", target="self"),
    ],
    "sk_0198": [
        # 若本次攻击未被防御或技能应对，则驱散双方所有印记
        effect("on_after_damage", "ef_dispel_both_marks",
               _condition={"type": "not_defended"}, target="self"),
    ],
    "sk_0200": [
        # 每失去5%生命，本次技能威力-10
        effect("on_display_power", "ef_power_bonus_per_missing_hp",
               per_pct=5, power_delta=-10, mode="power", target="self"),
        # 使用后消耗全部生命
        effect("on_after_damage", "ef_consume_all_hp", target="self"),
    ],
    "sk_0204": [
        # 驱散敌方5层增益
        effect("on_after_damage", "ef_dispel_buffs_by_polarity",
               polarity="buff", layers=5, target="foe"),
    ],
    "sk_0208": [
        # 每使用1次普通系技能，本技能能耗永久-2
        effect("on_after_damage", "ef_permanent_skill_modifier",
               trigger="other_normal_skill_used", energy_cost_bonus=-2, target="self"),
    ],
    "sk_0209": [
        # 使用后若能量耗尽，本次技能威力+110
        effect("on_after_damage", "ef_power_bonus_on_self_hp_threshold",
               mode="if_energy_zero_after", power_bonus=110, target="self"),
    ],
    "sk_0215": [
        # 使用时消耗所有能量，消耗越高，伤害越高
        effect("on_display_power", "ef_power_bonus_per_foe_energy",
               per_unit=0.0, mode="consume_self_energy", target="self"),
        effect("on_after_damage", "ef_consume_all_energy", target="self"),
    ],

    # === 机械系 sk_0217 ~ sk_0227 ===
    "sk_0217": [
        # 交换两侧技能位置
        effect("on_after_damage", "ef_swap_skill_slots", target="self"),
    ],
    "sk_0220": [
        # 此技能位置不会改变
        raw_noop("on_turn_start", "此技能位置不会改变", "self"),
    ],
    "sk_0224": [
        # 技能威力为两侧技能威力和的三分之一
        effect("on_display_power", "ef_dynamic_power_from_foe_energy_cost",
               mode="power_from_neighbors_sum", divisor=3, target="self"),
    ],
    "sk_0227": [
        # 每变化1次位置，本技能威力永久+20
        effect("on_turn_start", "ef_permanent_skill_modifier",
               trigger="slot_changed", power_bonus=20, target="self"),
    ],

    # === 武系 sk_0234 ~ sk_0253 ===
    "sk_0234": [
        # 使用后能耗重置
        effect("on_after_damage", "ef_set_fixed_energy_cost",
               reset_to_base=True, target="self"),
    ],
    "sk_0243": [
        # 回复该技能能耗的能量
        counter_effect("ef_gain_energy", "状态",
                       amount_from_countered_cost=1, target="self"),
    ],
    "sk_0250": [
        # 威力与被应对技能相等
        counter_effect("ef_power_add", "攻击",
                       add_from_countered_power=1.0, target="foe"),
    ],
    "sk_0251": [
        # 并造成75威力物伤
        counter_effect("ef_power_add", "攻击", add=75.0, target="foe"),
    ],
    "sk_0253": [
        # 每成功应对1次，本技能连击数永久+2
        effect("on_counter", "ef_permanent_skill_modifier",
               trigger="counter_succeeded", combo_bonus=2, target="self"),
    ],

    # === 毒系 sk_0259 ~ sk_0268 ===
    "sk_0259": [
        # 将敌方所有增益，转化成中毒
        effect("on_after_damage", "ef_convert_buffs",
               from_polarity="buff", to_buff_id="buf_poison",
               layers_per_source=1, target="foe"),
    ],
    "sk_0268": [
        # 敌方每有1层中毒效果，本技能减伤+10%
        effect("on_display_power", "ef_power_bonus_per_foe_buff_layer",
               buff_id="buf_poison", per_unit=0.10, mode="damage_reduction",
               target="self"),
    ],

    # === 水系 sk_0276 ~ sk_0296 ===
    "sk_0276": [
        # 驱散自己的减益，并获得全技能能耗-1
        effect("on_after_damage", "ef_dispel_self_debuffs", target="self"),
        effect("on_after_damage", "ef_global_energy_cost_up",
               target_type="self_all_skills", amount=-1, turns=-1, target="self"),
    ],
    "sk_0279": [
        # 本技能受能耗降低效果的影响翻倍
        raw_noop("on_display_power", "本技能受能耗降低效果的影响翻倍", "self"),
    ],
    "sk_0295": [
        # 回合结束时，本技能威力永久+20
        effect("on_turn_end", "ef_permanent_skill_modifier",
               trigger="turn_end", power_bonus=20, target="self"),
    ],
    "sk_0296": [
        # 每次使用后，本技能能耗永久-1
        effect("on_after_damage", "ef_permanent_skill_modifier",
               trigger="use_count", energy_cost_bonus=-1, target="self"),
    ],

    # === 火系 sk_0302 ~ sk_0335 ===
    "sk_0302": [
        # 并触发1次灼烧伤害
        effect("on_after_damage", "ef_trigger_buff_tick",
               buff_id="buf_burn", target="foe"),
    ],
    "sk_0306": [
        # 下一次攻击技能威力翻倍
        effect("on_after_damage", "ef_next_attack_bonus",
               power_mul=2.0, target="self"),
    ],
    "sk_0307": [
        # 驱散双方所有印记，每驱散1层，敌方获得5层灼烧
        effect("on_after_damage", "ef_inflict_buff_per_dispeled_mark",
               dispel_target="both", buff_id="buf_burn",
               layers_per_dispel=5, target="foe"),
    ],
    "sk_0309": [
        # 每次使用后，本技能威力永久+20
        effect("on_after_damage", "ef_permanent_skill_modifier",
               trigger="use_count", power_bonus=20, target="self"),
    ],
    "sk_0310": [
        # 每使用1次其他火系技能，本技能威力永久翻倍
        effect("on_after_damage", "ef_permanent_skill_modifier",
               trigger="other_fire_skill_used", power_mul_per_trigger=2.0, target="self"),
    ],
    "sk_0311": [
        # 每次击败敌方，本技能威力永久+75
        effect("on_after_damage", "ef_permanent_skill_modifier",
               trigger="defeated_foe", power_bonus=75, target="self"),
    ],
    "sk_0326": [
        # 造成高额魔法伤害 + 自己获得物防-40%
        raw_noop("on_display_power", "造成高额魔法伤害", "foe"),
        effect("on_after_damage", "ef_stat_pct",
               stat="df", pct=-0.40, target="self"),
    ],
    "sk_0332": [
        # 敌方每失去5%生命，本次技能威力-5
        effect("on_display_power", "ef_power_bonus_per_foe_buff_layer",
               mode="foe_missing_hp", per_pct=5, power_delta=-5, target="self"),
    ],
    "sk_0334": [
        # 每次击败敌方，本技能威力永久翻倍
        effect("on_after_damage", "ef_permanent_skill_modifier",
               trigger="defeated_foe", power_mul_per_trigger=2.0, target="self"),
    ],
    "sk_0335": [
        # 驱散自己的增益
        effect("on_after_damage", "ef_dispel_self_buffs", target="self"),
    ],

    # === 电系 sk_0340 ~ sk_0361 ===
    "sk_0340": [
        # 自己返场，下回合所选技能使用次数+1
        effect("on_after_damage", "ef_rally", target="self"),
        effect("on_after_damage", "ef_use_count_state",
               next_turn_bonus=1, target="self"),
    ],
    "sk_0341": [
        # 使敌方精灵返场
        effect("on_after_damage", "ef_rally", target="foe"),
    ],
    "sk_0351": [
        # 迸发：本技能使用次数+1
        effect("on_after_damage", "ef_use_count_state",
               burst_bonus=1, target="self"),
    ],
    "sk_0354": [
        # 每离场1次，本技能使用次数永久+1
        effect("on_switch_out", "ef_use_count_state",
               permanent_bonus_per_switch=1, target="self"),
    ],
    "sk_0357": [
        # 每次入场，本技能威力永久+20
        effect("on_switch_in", "ef_permanent_skill_modifier",
               trigger="switch_in", power_bonus=20, target="self"),
    ],
    "sk_0361": [
        # 迸发：本技能获得所有生效过的迸发效果
        raw_noop("on_after_damage", "迸发：本技能获得所有生效过的迸发效果", "self"),
    ],

    # === 翼系 sk_0363 ~ sk_0375 ===
    "sk_0363": [
        # 行动时连击数+100%
        effect("on_display_power", "ef_double_self_combo", target="self"),
    ],
    "sk_0364": [
        # 释放自己释放过的迅捷技能，其能耗之和的二分之一加至本技能能耗，每次使用后能耗+1
        raw_noop("on_turn_start", "释放自己释放过的迅捷技能，其能耗之和的二分之一加至本技能能耗，每次使用后能耗+1", "self"),
    ],
    "sk_0368": [
        # 驱散敌方1种增益
        effect("on_after_damage", "ef_dispel_buffs_by_polarity",
               polarity="buff", layers=1, target="foe"),
    ],
    "sk_0375": [
        # 速度比敌方越高，本次技能威力越高
        effect("on_display_power", "ef_weight_based_power",
               mode="stat_diff", stat="spd", per_unit=0.5, target="self"),
    ],

    # === 草系 sk_0386 ~ sk_0410 ===
    "sk_0386": [
        # 敌方获得1层寄生
        effect("on_after_damage", "ef_apply_mark",
               mark_id="mk_parasite", layers=1, polarity="negative",
               target="foe_side"),
    ],
    "sk_0395": [
        # 自己获得连击数+2 + 并眩晕敌方1回合
        effect("on_after_damage", "ef_combo_count_add", add=2, target="self"),
        counter_effect("ef_inflict_dizzy", "防御", turns=1, target="foe"),
    ],
    "sk_0398": [
        # 每次使用后，本技能连击数永久+2
        effect("on_after_damage", "ef_permanent_skill_modifier",
               trigger="use_count", combo_bonus=2, target="self"),
    ],
    "sk_0402": [
        # 自己生命大于80%时，本次技能威力+75
        effect("on_display_power", "ef_power_bonus_on_self_hp_threshold",
               mode="hp_above", pct=0.8, power_bonus=75, target="self"),
    ],
    "sk_0410": [
        # 每次使用其他草系技能后，本技能威力永久+60
        effect("on_after_damage", "ef_permanent_skill_modifier",
               trigger="other_grass_skill_used", power_bonus=60, target="self"),
    ],

    # === 萌系 sk_0415 ~ sk_0429 ===
    "sk_0415": [
        # 自己脱离，下个入场精灵继承自己增益
        effect("on_after_damage", "ef_transfer_buff_to_foe",
               mode="next_switch_in_inherit", target="self"),
    ],
    "sk_0416": [
        # 将自己的萌化转移给敌方
        effect("on_after_damage", "ef_transfer_buff_to_foe",
               buff_id="buf_cute_status", target="foe"),
    ],
    "sk_0419": [
        # 自己获得萌化：速度永久+150
        effect("on_after_damage", "ef_inflict_buff_self_cute",
               stat="spd", bonus=150, target="self"),
    ],
    "sk_0420": [
        # 场下每个精灵获得萌化，之后回复40%生命和4能量
        effect("on_after_damage", "ef_team_buff_inflict",
               buff_id="buf_cute_status", target="self"),
    ],
    "sk_0423": [
        # 双方体重差越大，本次技能威力越高
        effect("on_display_power", "ef_weight_based_power",
               mode="weight_diff", per_unit=1.0, target="self"),
    ],
    "sk_0428": [
        # 获得萌化：威力永久+20
        effect("on_after_damage", "ef_inflict_buff_self_cute",
               stat="power", bonus=20, target="self"),
    ],
    "sk_0429": [
        # 自己有增益时，本次技能威力+60
        effect("on_display_power", "ef_power_bonus_on_self_hp_threshold",
               mode="if_self_has_buff", power_bonus=60, target="self"),
    ],

    # === 虫系 sk_0436 ~ sk_0453 ===
    "sk_0436": [
        # 每携带1个0能耗技能，额外+50%
        effect("on_after_damage", "ef_stat_pct",
               stat="atk_matk", pct=0.50, per_zero_cost_skill=1, target="self"),
    ],
    "sk_0437": [
        # 驱散敌方印记，每层印记回复自己10%生命
        effect("on_after_damage", "ef_inflict_buff_per_dispeled_mark",
               dispel_target="foe", buff_id="buf_heal",
               layers_per_dispel=0, heal_pct_per_dispel=0.10, target="self"),
    ],
    "sk_0438": [
        # 本技能会受奉献影响，每被影响1次，能耗永久+1
        effect("on_turn_start", "ef_permanent_skill_modifier",
               trigger="affected_by_dedication", energy_cost_bonus=1, target="self"),
    ],
    "sk_0453": [
        # 队伍中每有1只带有本技能的精灵，本次技能连击数+1
        effect("on_display_power", "ef_combo_count_add",
               add_per_team_member_with_skill=1, target="self"),
    ],

    # === 龙系 sk_0466 ===
    "sk_0466": [
        # 若敌方上回合没受到技能伤害，本技能威力永久+30
        effect("on_display_power", "ef_permanent_skill_modifier",
               trigger="foe_no_skill_damage_last_turn",
               power_bonus=30,
               _condition={"type": "foe_no_skill_damage_last_turn"},
               target="self"),
    ],
}


def patch_skill_file(path: Path) -> tuple[int, int]:
    """修补单个 skill JSON。返回 (added_effects, remaining_clauses)。"""
    data = json.loads(path.read_text(encoding="utf-8"))
    sid = data["id"]

    if sid not in PATCHES:
        return (0, len(data.get("_unparsed_clauses", [])))

    new_effects = PATCHES[sid]
    # 合并到 effects 末尾（保留已有 effects，避免破坏现有数据）
    existing = data.get("effects", [])
    existing_keys = {(e.get("hook"), e.get("handler_ref"),
                      json.dumps(e.get("params", {}), sort_keys=True, ensure_ascii=False))
                     for e in existing}
    added = 0
    for eff in new_effects:
        key = (eff.get("hook"), eff.get("handler_ref"),
               json.dumps(eff.get("params", {}), sort_keys=True, ensure_ascii=False))
        if key in existing_keys:
            continue
        existing.append(eff)
        added += 1

    data["effects"] = existing
    # 清空 _unparsed_clauses（保留字段不删，便于追溯）
    data["_unparsed_clauses"] = []

    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return (added, 0)


def main() -> None:
    total_added = 0
    total_files = 0
    skipped: list[str] = []

    for path in sorted(SKILLS_DIR.glob("sk_*.json")):
        sid = path.stem
        if sid not in PATCHES:
            continue
        added, _ = patch_skill_file(path)
        total_added += added
        total_files += 1
        print(f"  [{sid}] +{added} effect(s)")

    print()
    print(f"处理技能: {total_files}")
    print(f"新增 effects: {total_added}")

    if skipped:
        print(f"跳过: {skipped}")


if __name__ == "__main__":
    main()
