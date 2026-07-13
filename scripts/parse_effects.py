"""把所有技能的 _description 解析为结构化 effects 数组。

策略：每个 description 按标点拆成 clauses，每个 clause 用一组正则匹配。
匹配成功 → 生成 effect dict；失败 → 加入 _unparsed_clauses。

覆盖的 Tier 1 模式：
- 纯伤害（"造成物伤/魔伤", "对敌方精灵造成物理/魔法伤害"）→ 无 effects
- "X连击" → combo_tag=true, effect on_damage_calc ef_combo_count_set
- "减伤X%" → effect on_damage_calc ef_set_damage_reduction
- "X层燃烧/中毒/冻结/星陨/萌化/麻痹/灼烧/迷惑" → effect on_after_damage ef_apply_buff
- "X层<名>印记" → effect on_after_damage ef_apply_mark
- "回复X%生命" → effect on_after_damage ef_heal_pct_max_hp
- "回复X能量" / "失去X能量" → effect on_after_damage ef_gain_energy/ef_lose_energy
- "<属性>+/-X%" → effect on_after_damage ef_stat_pct
- "<属性>+/-X"（无%）→ 视为威力加成（on_display_power）或属性（需上下文）
- "威力+/-X" / "威力×Y" → effect on_display_power ef_power_add / ef_power_mul
- "将天气改为<X>" → effect on_after_damage ef_set_weather

应对类（带"应对X："的 clause）单独解析为 hook="on_counter" 的 effect。

复杂条件效果（Tier 3）→ 留空，加入 _unparsed_clauses。
"""
from __future__ import annotations

import io
import json
import re
import sys
from pathlib import Path

# Windows 控制台兼容
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

SKILLS_DIR = Path("rkrl/data/skills")

# ============ 字典：把中文状态名规范化为 buff_id / mark_id ============
#
# 重要区分（来源：https://www.taptap.cn/moment/714503666702221607）：
# - **Buff/Debuff**：挂在精灵身上，切换下场消失（除冰冻等少数）
# - **印记（Mark）**：挂在 side 上，切换不消失；每方最多 1 正面 + 1 负面
#
# wiki 核实过的 11 个系别印记（"星陨"等无"印记"字眼也按印记处理）：
#   毒=中毒印记 / 冰=减速印记 / 龙=龙噬印记 / 地=迟缓印记 / 幽=降灵印记
#   翼=风起印记 / 电=蓄电印记 / 水=湿润印记 / 草=光合印记
#   幻=星陨印记 / 普通=棘刺印记+攻击印记

# 普通 buff/debuff（切换消失）
BUFF_DICT = {
    "燃烧": "buf_burn",
    "灼烧": "buf_burn",
    "中毒": "buf_poison",  # 仅普通中毒；"中毒印记"用 MARK_DICT
    "冻结": "buf_freeze",
    "冰冻": "buf_freeze",
    "麻痹": "buf_paralysis",
    "睡眠": "buf_sleep",
    "睡着": "buf_sleep",
    "迷惑": "buf_confuse",
    "混乱": "buf_confuse",
    "萌化": "buf_cute_status",
    "诅咒": "buf_curse",
    "流血": "buf_bleed",
    "恐惧": "buf_fear",
    "失忆": "buf_amnesia",
    "束缚": "buf_bind",
    "瘫痪": "buf_paralysis",
    "石化": "buf_petrify",
}

# 印记关键词 → (mark_id, polarity)，wiki 核实
# 注意：这些是真正的 side-level mark，不是精灵 buff
MARK_DICT = {
    # 显式带"印记"字眼
    "中毒印记": ("mk_poison", "negative"),
    "减速印记": ("mk_slow_down", "negative"),
    "龙噬印记": ("mk_dragon_eat", "positive"),
    "迟缓印记": ("mk_sluggish", "negative"),
    "降灵印记": ("mk_spirit_down", "negative"),
    "风起印记": ("mk_wind_rise", "positive"),
    "蓄电印记": ("mk_charge_electric", "positive"),
    "湿润印记": ("mk_wet", "positive"),
    "光合印记": ("mk_photosynthesis", "positive"),
    "星陨印记": ("mk_starfall", "negative"),
    "棘刺印记": ("mk_thorns", "negative"),
    "攻击印记": ("mk_attack", "positive"),
    "蓄势印记": ("mk_charging_posture", "positive"),  # 别名
    # 隐式印记（无"印记"字眼，但 wiki 已核实为印记机制）
    "星陨": ("mk_starfall", "negative"),  # 幻系核心机制
}

# 隐式印记集合：BUFF_DICT 中冲突时优先按印记处理
IMPLICIT_MARK_NAMES = {"星陨"}

# 属性中文 → 英文 stat key
STAT_DICT = {
    "物攻": "atk", "攻击": "atk",
    "魔攻": "matk",
    "物防": "df", "防御": "df",
    "魔防": "mdf", "特防": "mdf",
    "速度": "spd",
    "双攻": None,  # 同时影响物攻和魔攻
    "双防": None,  # 同时影响物防和魔防
}

# 天气关键词 → weather id
WEATHER_DICT = {
    "暴风雪": "blizzard",
    "沙暴": "sandstorm",
    "晴天": "sunny",
    "雨": "rain",
    "冰雹": "hail",
    "风": "wind",
}

# 应对奖励：<condition> → 触发标识
COUNTER_MAP = {
    "应对攻击": "attack",
    "应对防御": "defense",
    "应对状态": "state",
}


# ============ 解析函数 ============

def split_clauses(desc: str) -> list[str]:
    """按标点拆分描述。"""
    parts = re.split(r"[，。；,;]", desc)
    return [p.strip() for p in parts if p.strip()]


def _resolve_target_from_phrase(phrase: str) -> str:
    """根据 clause 中的"自己/敌方"关键词决定 target。"""
    if "自己" in phrase:
        return "self"
    if "敌方" in phrase or "对手" in phrase:
        return "foe"
    return "foe"  # 默认目标


def parse_layered_buff(clause: str) -> dict | None:
    """匹配 'X层<状态>' 或 '<状态>' (无层数时默认1层)。

    注意：隐式印记（如"星陨"）由 parse_layered_mark 处理，这里跳过。
    """
    # 跳过隐式印记（防止与 mark parser 冲突）
    for implicit_name in IMPLICIT_MARK_NAMES:
        if implicit_name in clause:
            return None
    # X层<状态>
    m = re.search(r"(\d+)层(燃烧|灼烧|中毒|冻结|冰冻|麻痹|睡眠|睡着|迷惑|混乱|萌化|诅咒|流血|恐惧|失忆|束缚|瘫痪|石化)", clause)
    if m:
        layers = int(m.group(1))
        name = m.group(2)
        buff_id = BUFF_DICT.get(name)
        if buff_id:
            target = _resolve_target_from_phrase(clause)
            return {
                "hook": "on_after_damage",
                "handler_ref": "ef_apply_buff",
                "params": {
                    "buff_id": buff_id, "target": target, "layers": layers,
                    "max_layers": 99, "polarity": "debuff",
                    "persistent_on_switch": False, "expires_in": None,
                    "hooks": [],
                },
            }
    return None


def parse_layered_mark(clause: str) -> dict | None:
    """匹配 'X层<名>印记' 或 'X层<隐式印记名>'（如 "3层星陨"）。

    优先按 MARK_DICT 中的顺序匹配（带"印记"字眼在前，隐式印记在后）。
    """
    for cn, (mk_id, polarity) in MARK_DICT.items():
        m = re.search(rf"(\d+)层{cn}", clause)
        if m:
            layers = int(m.group(1))
            target_side = _resolve_target_from_phrase(clause)
            return {
                "hook": "on_after_damage",
                "handler_ref": "ef_apply_mark",
                "params": {
                    "mark_id": mk_id, "polarity": polarity,
                    "target": "foe_side" if target_side == "foe" else "self_side",
                    "expires_in": None, "hooks": [],
                    "_layers": layers,  # 印记 v1 不支持 layers，记在元数据
                },
            }
    # 也匹配无层数的"<名>印记"（默认 1 层）
    m = re.search(r"(中毒|减速|龙噬|迟缓|降灵|风起|蓄电|湿润|光合|星陨|棘刺|攻击|蓄势)印记", clause)
    if m:
        name = m.group(1) + "印记"
        if name in MARK_DICT:
            mk_id, polarity = MARK_DICT[name]
            target_side = _resolve_target_from_phrase(clause)
            return {
                "hook": "on_after_damage",
                "handler_ref": "ef_apply_mark",
                "params": {
                    "mark_id": mk_id, "polarity": polarity,
                    "target": "foe_side" if target_side == "foe" else "self_side",
                    "expires_in": None, "hooks": [],
                    "_layers": 1,
                },
            }
    return None


def parse_heal(clause: str) -> dict | None:
    """匹配 '回复X%生命' 或 '回复X%HP'。"""
    m = re.search(r"回复(\d+)%(?:生命|HP|hp|血)", clause)
    if m:
        pct = int(m.group(1)) / 100.0
        target = _resolve_target_from_phrase(clause)
        return {
            "hook": "on_after_damage",
            "handler_ref": "ef_heal_pct_max_hp",
            "params": {"pct": pct, "target": target},
        }
    return None


def parse_gain_energy(clause: str) -> dict | None:
    """匹配 '回复X能量' / '获得X能量'。"""
    m = re.search(r"(?:回复|获得)(\d+)能量", clause)
    if m:
        gain = int(m.group(1))
        target = _resolve_target_from_phrase(clause)
        return {
            "hook": "on_after_damage",
            "handler_ref": "ef_gain_energy",
            "params": {"gain": gain, "target": target},
        }
    return None


def parse_lose_energy(clause: str) -> dict | None:
    """匹配 '失去X能量' / '扣除X能量' / '消耗X能量'。"""
    m = re.search(r"(?:失去|扣除|消耗|减少)(\d+)能量", clause)
    if m:
        lose = int(m.group(1))
        target = _resolve_target_from_phrase(clause)
        return {
            "hook": "on_after_damage",
            "handler_ref": "ef_lose_energy",
            "params": {"lose": lose, "target": target},
        }
    return None


def parse_damage_reduction(clause: str) -> dict | None:
    """匹配 '减伤X%'。"""
    m = re.search(r"减伤(\d+)%", clause)
    if m:
        reduction = int(m.group(1)) / 100.0
        return {
            "hook": "on_damage_calc",
            "handler_ref": "ef_set_damage_reduction",
            "params": {"reduction": reduction},
        }
    return None


def parse_combo(clause: str) -> dict | None:
    """匹配 'X连击'。"""
    m = re.search(r"(\d+)连击", clause)
    if m:
        count = int(m.group(1))
        return {
            "hook": "on_damage_calc",
            "handler_ref": "ef_combo_count_set",
            "params": {"count": count},
        }
    return None


def parse_weather(clause: str) -> dict | None:
    """匹配 '将天气改为<X>' / '天气改为<X>'。"""
    m = re.search(r"天气(?:改为|变成)(\S+?)(?:[，。,;]|$)", clause)
    if m:
        weather_cn = m.group(1).strip()
        weather_id = WEATHER_DICT.get(weather_cn, weather_cn)
        return {
            "hook": "on_after_damage",
            "handler_ref": "ef_set_weather",
            "params": {"weather": weather_id, "turns": 5},
        }
    return None


def parse_stat_pct(clause: str) -> list[dict]:
    """匹配 '<属性>+/-X%'（可能含"双攻/双防"，返回多个 effect）。"""
    effects = []
    target = _resolve_target_from_phrase(clause)

    # 先处理"双攻"/"双防"
    m = re.search(r"双攻([+-]\d+)%", clause)
    if m:
        pct = int(m.group(1))
        for stat in ("atk", "matk"):
            effects.append({
                "hook": "on_after_damage",
                "handler_ref": "ef_stat_pct",
                "params": {"stat": stat, "pct": pct, "target": target},
            })
    m = re.search(r"双防([+-]\d+)%", clause)
    if m:
        pct = int(m.group(1))
        for stat in ("df", "mdf"):
            effects.append({
                "hook": "on_after_damage",
                "handler_ref": "ef_stat_pct",
                "params": {"stat": stat, "pct": pct, "target": target},
            })

    # 单属性 "<属性>+[X]%" or "<属性>-[X]%"
    for cn, stat in STAT_DICT.items():
        if stat is None:
            continue
        m = re.search(rf"{cn}([+-]\d+)%", clause)
        if m:
            pct = int(m.group(1))
            effects.append({
                "hook": "on_after_damage",
                "handler_ref": "ef_stat_pct",
                "params": {"stat": stat, "pct": pct, "target": target},
            })
    return effects


def parse_power_bonus(clause: str) -> dict | None:
    """匹配 '威力+/-X' 或 '威力×Y' / '威力*Y'。"""
    m = re.search(r"威力([+-]\d+)(?!%)", clause)
    if m:
        add = int(m.group(1))
        return {
            "hook": "on_display_power",
            "handler_ref": "ef_power_add",
            "params": {"add": float(add)},
        }
    m = re.search(r"威力[×*x](\d+(?:\.\d+)?)", clause)
    if m:
        mul = float(m.group(1))
        return {
            "hook": "on_display_power",
            "handler_ref": "ef_power_mul",
            "params": {"mul": mul},
        }
    return None


def parse_priority(clause: str) -> dict | None:
    """匹配 '先手+N'。记录为元数据（v1 不直接影响 priority，但记下来）。

    返回 noop effect，把 priority 信息记在 params 里，实施期可读。
    """
    m = re.search(r"先手\+(\d+)", clause)
    if m:
        return {
            "hook": "on_after_damage",
            "handler_ref": "ef_noop",
            "params": {"_priority_bonus": int(m.group(1))},
        }
    return None


def parse_power_permanent(clause: str) -> dict | None:
    """匹配 '本技能威力永久+X' / '本技能威力永久翻倍'。

    v1 简化：当作本次技能威力加成处理（不持久化）。
    """
    m = re.search(r"本技能威力永久\+(\d+)", clause)
    if m:
        return {
            "hook": "on_display_power",
            "handler_ref": "ef_power_add",
            "params": {"add": float(m.group(1))},
        }
    if "本技能威力永久翻倍" in clause:
        return {
            "hook": "on_display_power",
            "handler_ref": "ef_power_mul",
            "params": {"mul": 2.0},
        }
    return None


def parse_power_current(clause: str) -> dict | None:
    """匹配 '本次技能威力+X' / '本次技能连击数+N'。"""
    m = re.search(r"本次技能威力\+(\d+)", clause)
    if m:
        return {
            "hook": "on_display_power",
            "handler_ref": "ef_power_add",
            "params": {"add": float(m.group(1))},
        }
    m = re.search(r"本次技能连击数\+(\d+)", clause)
    if m:
        return {
            "hook": "on_damage_calc",
            "handler_ref": "ef_combo_count_set",
            "params": {"count_add": int(m.group(1))},
        }
    return None


def parse_lifesteal(clause: str) -> dict | None:
    """匹配 '并吸血X%'。"""
    m = re.search(r"吸血(\d+)%", clause)
    if m:
        pct = int(m.group(1)) / 100.0
        return {
            "hook": "on_after_damage",
            "handler_ref": "ef_heal_pct_max_hp",
            "params": {"pct": pct, "target": "self"},
        }
    return None


def parse_global_energy_cost(clause: str) -> dict | None:
    """匹配 '全技能能耗+N' / '全技能能耗-N'。"""
    m = re.search(r"全技能能耗([+-]\d+)", clause)
    if m:
        amount = int(m.group(1))
        target = _resolve_target_from_phrase(clause)
        return {
            "hook": "on_after_damage",
            "handler_ref": "ef_global_energy_cost_up",
            "params": {"amount": abs(amount), "target": target,
                       "_original_sign": "up" if amount > 0 else "down"},
        }
    return None


def parse_dispel(clause: str) -> dict | None:
    """匹配 '驱散<目标>所有印记' / '清除<目标>印记'。"""
    m = re.search(r"(?:驱散|清除|消除)(自己|敌方|对手)?(?:所有)?印记", clause)
    if m:
        target_phrase = m.group(1) or ""
        if "自己" in target_phrase:
            target = "self_side"
        else:
            target = "foe_side"  # 默认对手
        return {
            "hook": "on_after_damage",
            "handler_ref": "ef_dispel_marks",
            "params": {"which": "all", "target": target},
        }
    return None


def parse_power_double(clause: str) -> dict | None:
    """匹配 '本次技能威力翻倍'。"""
    if "本次技能威力翻倍" in clause or "本次威力翻倍" in clause:
        return {
            "hook": "on_display_power",
            "handler_ref": "ef_power_mul",
            "params": {"mul": 2.0},
        }
    return None


# ====== 特殊机制关键词（v1 标记为 metadata，不实际执行）======
SKILL_KEYWORD_TAGS = {
    "传动": "transmission",
    "迅捷": "swift",
    "蓄力": "charge_up",
    "脱离": "switch_out",
    "奉献": "sacrifice",
}


def parse_keyword_tag(clause: str) -> dict | None:
    """识别特殊机制关键词（传动/迅捷/蓄力/脱离/奉献），记为 metadata effect。"""
    for cn, tag in SKILL_KEYWORD_TAGS.items():
        if cn in clause:
            return {
                "hook": "on_after_damage",
                "handler_ref": "ef_noop",
                "params": {"_keyword_tag": tag, "_keyword_cn": cn},
            }
    return None


def parse_steal_energy(clause: str) -> dict | None:
    """匹配 '偷取敌方N能量' / '夺取N能量'。"""
    m = re.search(r"(?:偷取|夺取)(?:敌方)?(\d+)能量", clause)
    if m:
        amount = int(m.group(1))
        return {
            "hook": "on_after_damage",
            "handler_ref": "ef_steal_energy",
            "params": {"amount": amount, "target": "foe"},
        }
    return None


def parse_unlayered_mark(clause: str) -> dict | None:
    """匹配不带层数的印记施加，如 '敌方获得星陨' / '施加星陨'。"""
    for name in IMPLICIT_MARK_NAMES:
        if re.search(rf"(?:获得|施加|添加){name}", clause):
            mk_id, polarity = MARK_DICT[name]
            target_side = _resolve_target_from_phrase(clause)
            return {
                "hook": "on_after_damage",
                "handler_ref": "ef_apply_mark",
                "params": {
                    "mark_id": mk_id, "polarity": polarity,
                    "target": "foe_side" if target_side == "foe" else "self_side",
                    "expires_in": None, "hooks": [],
                    "_layers": 1,
                },
            }
    return None


def parse_duration_modifier(clause: str) -> dict | None:
    """匹配 '持续N回合' - 记为 metadata。"""
    m = re.search(r"持续(\d+)回合", clause)
    if m:
        return {
            "hook": "on_after_damage",
            "handler_ref": "ef_noop",
            "params": {"_duration_turns": int(m.group(1))},
        }
    return None


def parse_combo_permanent(clause: str) -> dict | None:
    """匹配 '本技能连击数永久+N' - v1 简化为本次+N。"""
    m = re.search(r"本技能连击数永久\+(\d+)", clause)
    if m:
        return {
            "hook": "on_damage_calc",
            "handler_ref": "ef_combo_count_set",
            "params": {"count": int(m.group(1)) + 1, "_permanent_bonus": int(m.group(1))},
        }
    return None


def parse_stat_flat(clause: str) -> list[dict]:
    """匹配 '速度+N' / '物攻-N' 等不带 % 的纯数值属性修改。

    v1 简化：N/10 当作 stat_stages（与 stat_pct 同处理）。
    """
    effects = []
    target = _resolve_target_from_phrase(clause)
    for cn, stat in STAT_DICT.items():
        if stat is None:
            continue
        m = re.search(rf"{cn}([+-]\d+)(?!%)", clause)
        if m:
            val = int(m.group(1))
            stages_delta = val // 10
            effects.append({
                "hook": "on_after_damage",
                "handler_ref": "ef_stat_pct",
                "params": {"stat": stat, "pct": stages_delta * 10, "target": target,
                           "_original_flat": val},
            })
    return effects


# ====== 复杂条件 clause 解析 ======

CONDITION_PATTERNS = [
    (r"若敌方本回合替换精灵", {"type": "foe_replaced_this_turn"}),
    (r"敌方本回合替换精灵", {"type": "foe_replaced_this_turn"}),
    (r"若敌方有冻结", {"type": "foe_has_freeze"}),
    (r"敌方有冻结", {"type": "foe_has_freeze"}),
    (r"若敌方能量等于0", {"type": "foe_energy_zero"}),
    (r"敌方能量等于0", {"type": "foe_energy_zero"}),
    (r"若先于敌方攻击", {"type": "first_strike"}),
    (r"若后手攻击", {"type": "after_strike"}),
    (r"若上回合应对成功", {"type": "counter_succeeded_last_turn"}),
    (r"若上回合使用状态技能", {"type": "used_state_skill_last_turn"}),
    (r"若本次攻击未被防御或技能应对", {"type": "not_defended"}),
    (r"若击败敌方", {"type": "defeated_foe"}),
    (r"若使用本技能击败敌方", {"type": "defeated_foe"}),
    (r"若自己的生命低于50%", {"type": "self_hp_below", "pct": 0.5}),
    (r"若生命高于50%", {"type": "self_hp_above", "pct": 0.5}),
    (r"能量不足时", {"type": "self_energy_zero"}),
]


def parse_conditional_clause(clause: str) -> dict | None:
    """尝试匹配 '若X' / 'X时' 条件，返回带 _condition 的 metadata effect。"""
    m = re.search(r"若敌方能量小于等于(\d+)", clause)
    if m:
        return {
            "hook": "on_after_damage",
            "handler_ref": "ef_noop",
            "params": {"_condition": {"type": "foe_energy_lte", "n": int(m.group(1))},
                       "_then_raw": clause},
        }
    for pattern, cond in CONDITION_PATTERNS:
        if re.search(pattern, clause):
            return {
                "hook": "on_after_damage",
                "handler_ref": "ef_noop",
                "params": {"_condition": cond, "_then_raw": clause},
            }
    return None


def parse_dynamic_value_clause(clause: str) -> dict | None:
    """解析动态值 clause（如 '本技能威力等于敌方精灵技能总能耗的10倍'）。"""
    m = re.search(r"本技能威力等于.*?总能耗.*?(\d+)倍", clause)
    if m:
        return {
            "hook": "on_display_power",
            "handler_ref": "ef_dynamic_power_from_foe_energy_cost",
            "params": {"multiplier": float(m.group(1))},
        }
    m = re.search(r"能耗固定为(\d+)", clause)
    if m:
        return {
            "hook": "on_after_damage",
            "handler_ref": "ef_set_fixed_energy_cost",
            "params": {"cost": int(m.group(1))},
        }
    if re.search(r"(?:降低值|回复值)等于.*?总能耗", clause):
        is_half = "一半" in clause
        is_double = "2倍" in clause
        return {
            "hook": "on_after_damage",
            "handler_ref": "ef_noop",
            "params": {"_dynamic": "foe_total_energy_cost",
                       "_half": is_half, "_double": is_double},
        }
    if "层数等于敌方印记层数" in clause:
        return {
            "hook": "on_after_damage",
            "handler_ref": "ef_dynamic_layers_from_foe_marks",
            "params": {"target": "foe", "buff_id": "buf_starfall"},
        }
    return None


def parse_special_action_clause(clause: str) -> dict | None:
    """解析特殊动作 clause（交换/翻倍等）。"""
    if "交换生命比例" in clause or "互换生命比例" in clause:
        return {"hook": "on_after_damage", "handler_ref": "ef_hp_ratio_swap", "params": {}}
    if "交换增益和减益" in clause or "互换增益和减益" in clause:
        return {"hook": "on_after_damage", "handler_ref": "ef_buff_swap", "params": {}}
    if "敌方精灵减益的层数翻倍" in clause or "减益层数翻倍" in clause:
        return {"hook": "on_after_damage", "handler_ref": "ef_double_foe_buff_layers",
                "params": {"target": "foe"}}
    if "灼烧翻倍" in clause:
        return {"hook": "on_after_damage", "handler_ref": "ef_double_foe_buff_layers",
                "params": {"target": "foe", "buff_id": "buf_burn"}}
    if "冻结翻倍" in clause:
        return {"hook": "on_after_damage", "handler_ref": "ef_double_foe_buff_layers",
                "params": {"target": "foe", "buff_id": "buf_freeze"}}
    if "本次技能连击数翻倍" in clause:
        return {"hook": "on_damage_calc", "handler_ref": "ef_double_self_combo", "params": {}}
    if "星陨层数翻倍" in clause:
        return {"hook": "on_after_damage", "handler_ref": "ef_noop",
                "params": {"_special": "double_starfall_layers", "target": "foe"}}
    return None


def parse_modifier_clause(clause: str) -> dict | None:
    """解析修饰符 clause。"""
    m = re.search(r"且(物攻|魔攻|物防|魔防|速度)额外([+-]\d+)%", clause)
    if m:
        stat_map = {"物攻": "atk", "魔攻": "matk", "物防": "df",
                    "魔防": "mdf", "速度": "spd"}
        stat = stat_map.get(m.group(1))
        if stat:
            return {
                "hook": "on_after_damage",
                "handler_ref": "ef_stat_pct",
                "params": {"stat": stat, "pct": int(m.group(2)), "target": "self",
                           "_modifier": True},
            }
    m = re.search(r"消耗(\d+)%生命代替(\d+)能量", clause)
    if m:
        return {
            "hook": "on_after_damage",
            "handler_ref": "ef_noop",
            "params": {"_special": "hp_instead_of_energy",
                       "hp_pct": int(m.group(1)) / 100.0,
                       "energy_amount": int(m.group(2))},
        }
    m = re.search(r"本回合敌方使用的技能能耗\+(\d+)", clause)
    if m:
        return {
            "hook": "on_after_damage",
            "handler_ref": "ef_global_energy_cost_up",
            "params": {"amount": int(m.group(1)), "target": "foe",
                       "_this_turn_only": True},
        }
    m = re.search(r"造成(\d+)倍伤害", clause)
    if m:
        return {
            "hook": "on_display_power",
            "handler_ref": "ef_power_mul",
            "params": {"mul": float(m.group(1))},
        }
    m = re.search(r"获得(\d+)%吸血", clause)
    if m:
        return {
            "hook": "on_after_damage",
            "handler_ref": "ef_heal_pct_max_hp",
            "params": {"pct": int(m.group(1)) / 100.0, "target": "self"},
        }
    return None


def parse_counter_clause(clause: str) -> dict | None:
    """解析 '应对X：Y' 子句，返回 hook=on_counter 的 effect。"""
    m = re.search(r"应对(攻击|防御|状态)[:：](.+)", clause)
    if not m:
        return None
    cond_kind = m.group(1)  # 攻击/防御/状态
    content = m.group(2).strip()

    # 应对奖励模式
    if "打断" in content:
        return {
            "hook": "on_counter",
            "handler_ref": "ef_counter_interrupt",
            "params": {"condition": {"counter": cond_kind}, "interrupt_target": True},
        }
    # "本次威力变为 N 倍"
    m2 = re.search(r"威力变为(\d+)倍", content)
    if m2:
        return {
            "hook": "on_counter",
            "handler_ref": "ef_counter_power_mul",
            "params": {"condition": {"counter": cond_kind}, "mul": float(m2.group(1))},
        }
    if "威力翻倍" in content:
        return {
            "hook": "on_counter",
            "handler_ref": "ef_counter_power_mul",
            "params": {"condition": {"counter": cond_kind}, "mul": 2.0},
        }
    # "本次技能连击数翻倍"
    if "连击数翻倍" in content:
        return {
            "hook": "on_counter",
            "handler_ref": "ef_noop",
            "params": {"condition": {"counter": cond_kind}, "_counter_combo_double": True},
        }
    # "本次技能威力+N"
    m3 = re.search(r"威力\+(\d+)", content)
    if m3:
        return {
            "hook": "on_counter",
            "handler_ref": "ef_counter_power_add",
            "params": {"condition": {"counter": cond_kind}, "add": float(m3.group(1))},
        }
    # 应对：吸血 (自己获得50%吸血 → on_counter heal)
    m4 = re.search(r"(\d+)%吸血", content)
    if m4:
        return {
            "hook": "on_counter",
            "handler_ref": "ef_noop",
            "params": {"condition": {"counter": cond_kind}, "_counter_lifesteal_pct": int(m4.group(1)) / 100.0},
        }
    # 应对：能耗+N（被应对方）
    m5 = re.search(r"能耗\+(\d+)", content)
    if m5:
        return {
            "hook": "on_counter",
            "handler_ref": "ef_noop",
            "params": {"condition": {"counter": cond_kind}, "_counter_foe_energy_cost_up": int(m5.group(1))},
        }
    # 应对：复杂条件，记为 metadata 不实际执行
    return {
        "hook": "on_counter",
        "handler_ref": "ef_noop",
        "params": {"condition": {"counter": cond_kind}, "_raw": content},
    }


# ============ 主解析流程 ============

SIMPLE_PARSERS = [
    parse_layered_buff,
    parse_layered_mark,
    parse_heal,
    parse_gain_energy,
    parse_lose_energy,
    parse_damage_reduction,
    parse_combo,
    parse_weather,
    parse_power_bonus,
]

# 这些 clause 不需要解析（描述性）
SKIP_PHRASES = [
    "对敌方精灵造成物理伤害",
    "对敌方精灵造成魔法伤害",
    "造成物理伤害",
    "造成魔法伤害",
    "造成物伤",
    "造成魔伤",
    "造成伤害",
    "无效果",
    "无",
    "-",
]


def parse_description(description: str) -> tuple[list[dict], list[str], bool]:
    """解析描述，返回 (effects, unparsed_clauses, combo_tag)。"""
    if not description:
        return [], [], False

    effects: list[dict] = []
    unparsed: list[str] = []
    combo_tag = False

    clauses = split_clauses(description)

    for clause in clauses:
        # 跳过纯描述性 clause
        if any(clause == skip or clause.startswith(skip) for skip in SKIP_PHRASES):
            continue

        # 先看是不是应对 clause
        counter_effect = parse_counter_clause(clause)
        if counter_effect:
            effects.append(counter_effect)
            continue

        clause_matched = False

        # 处理 combo（同时设 combo_tag）
        combo_effect = parse_combo(clause)
        if combo_effect:
            effects.append(combo_effect)
            combo_tag = True
            clause_matched = True

        # 处理 减伤
        dr_effect = parse_damage_reduction(clause)
        if dr_effect:
            effects.append(dr_effect)
            clause_matched = True

        # 处理 priority（先手+N）
        pr_eff = parse_priority(clause)
        if pr_eff:
            effects.append(pr_eff)
            clause_matched = True

        # 处理永久威力加成（"本技能威力永久+X"）
        perm_eff = parse_power_permanent(clause)
        if perm_eff:
            effects.append(perm_eff)
            clause_matched = True

        # 处理本次威力加成（"本次技能威力+X"）
        cur_eff = parse_power_current(clause)
        if cur_eff:
            effects.append(cur_eff)
            clause_matched = True

        # 处理吸血（"并吸血X%"）
        lifestr = parse_lifesteal(clause)
        if lifestr:
            effects.append(lifestr)
            clause_matched = True

        # 处理全技能能耗（"全技能能耗+N"）
        gec = parse_global_energy_cost(clause)
        if gec:
            effects.append(gec)
            clause_matched = True

        # 处理驱散印记
        disp = parse_dispel(clause)
        if disp:
            effects.append(disp)
            clause_matched = True

        # 处理"本次技能威力翻倍"
        pdb = parse_power_double(clause)
        if pdb:
            effects.append(pdb)
            clause_matched = True

        # 处理偷取能量
        steal = parse_steal_energy(clause)
        if steal:
            effects.append(steal)
            clause_matched = True

        # 处理无层数印记（如 "敌方获得星陨"）
        umark = parse_unlayered_mark(clause)
        if umark:
            effects.append(umark)
            clause_matched = True

        # 处理持续 N 回合（metadata）
        dur = parse_duration_modifier(clause)
        if dur:
            effects.append(dur)
            clause_matched = True

        # 处理连击永久加成
        cperm = parse_combo_permanent(clause)
        if cperm:
            effects.append(cperm)
            clause_matched = True

        # 处理特殊关键词（传动/迅捷/蓄力/脱离/奉献）
        kwtag = parse_keyword_tag(clause)
        if kwtag:
            effects.append(kwtag)
            clause_matched = True

        # === 复杂条件 / 动态值 / 特殊动作 ===
        # 优先尝试特殊动作（最具体）
        sa = parse_special_action_clause(clause)
        if sa:
            effects.append(sa)
            clause_matched = True

        # 动态值
        dv = parse_dynamic_value_clause(clause)
        if dv:
            effects.append(dv)
            clause_matched = True

        # 修饰符
        mod = parse_modifier_clause(clause)
        if mod:
            effects.append(mod)
            clause_matched = True

        # 条件 clause（最低优先级，作为 fallback metadata）
        if not clause_matched:
            cond = parse_conditional_clause(clause)
            if cond:
                effects.append(cond)
                clause_matched = True

        # 通用 parsers
        for parser in SIMPLE_PARSERS:
            if parser in (parse_damage_reduction, parse_combo):
                continue
            result = parser(clause)
            if result:
                effects.append(result)
                clause_matched = True
                break

        # 属性百分比（可能返回多个）
        stat_effects = parse_stat_pct(clause)
        if stat_effects:
            effects.extend(stat_effects)
            clause_matched = True

        # 属性数值（"速度+70"，不带 %）—— 放最后防止误匹配
        if not clause_matched:
            stat_flat = parse_stat_flat(clause)
            if stat_flat:
                effects.extend(stat_flat)
                clause_matched = True

        if not clause_matched and not _is_skip_clause(clause):
            unparsed.append(clause)

    return effects, unparsed, combo_tag


def _is_skip_clause(clause: str) -> bool:
    """是否是描述性 clause，无需解析。"""
    for skip in SKIP_PHRASES:
        if skip in clause:
            return True
    # 单独的 "应对X" 短句（已被 can_counter 捕获）
    if re.match(r"^应对(攻击|防御|状态)$", clause):
        return True
    return False


# ============ 批量处理 ============

def main():
    skills = []
    for f in sorted(SKILLS_DIR.glob("sk_*.json")):
        skills.append(json.loads(f.read_text(encoding="utf-8")))

    total = len(skills)
    parsed_count = 0
    unparsed_count = 0
    effect_count = 0

    for s in skills:
        desc = s.get("_description", "")
        effects, unparsed, combo_tag = parse_description(desc)

        # 更新 skill JSON
        s["effects"] = effects
        if combo_tag:
            s["combo_tag"] = True
        if unparsed:
            s["_unparsed_clauses"] = unparsed
        else:
            s.pop("_unparsed_clauses", None)

        # 写回
        out_path = SKILLS_DIR / f"{s['id']}.json"
        out_path.write_text(json.dumps(s, ensure_ascii=False, indent=2), encoding="utf-8")

        if effects:
            parsed_count += 1
            effect_count += len(effects)
        if unparsed:
            unparsed_count += 1

    print(f"\n=== 解析结果 ===")
    print(f"总技能数: {total}")
    print(f"有 effects 的技能: {parsed_count} ({parsed_count*100//total}%)")
    print(f"完全无 effects 的技能（纯伤害）: {total - parsed_count}")
    print(f"有未解析 clause 的技能: {unparsed_count} ({unparsed_count*100//total}%)")
    print(f"总 effects 数: {effect_count}")
    print(f"平均每个有 effects 的技能: {effect_count/max(parsed_count,1):.1f} 个 effects")


if __name__ == "__main__":
    main()
