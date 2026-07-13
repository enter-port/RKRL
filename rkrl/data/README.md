# RKRL 数据集说明

## 技能 (skills/)

共 **468 个技能**，数据来源：[`ColinHong10/NRC_AI`](https://github.com/ColinHong10/NRC_AI) 的 `data/skills_all.csv`。
效果分类参考 [TapTap 印记合辑](https://www.taptap.cn/moment/714503666702221607) 与 [rocomwiki](https://rocomwiki.app/)。

每个技能一个 JSON 文件 `sk_NNNN.json`，格式：

```json
{
  "id": "sk_0018",
  "name": "冰点",
  "skill_type": "ice",
  "damage_class": "status",
  "tactic_class": "state",
  "power": 0,
  "energy_cost": 2,
  "hp_cost": 0,
  "priority": 0,
  "can_counter": true,
  "combo_tag": false,
  "effects": [
    {
      "hook": "on_after_damage",
      "handler_ref": "ef_apply_buff",
      "params": {
        "buff_id": "buf_freeze", "target": "foe", "layers": 5,
        "max_layers": 99, "polarity": "debuff",
        "persistent_on_switch": false, "expires_in": null, "hooks": []
      }
    }
  ],
  "_description": "敌方获得5层冻结，应对防御：额外获得5层。",
  "_source_spirit": "",
  "_unparsed_clauses": ["应对防御：额外获得5层"]
}
```

### Effects 覆盖率

| 类别 | 数量 | 处理方式 |
|---|---:|---|
| 纯伤害（无 effects） | 150 | effects=[] |
| 已解析 effects | 318 (68%) | 详见下表 |
| 含未解析复杂 clause | 99 (21%) | `_unparsed_clauses` 字段保留原文 |

剩余未解析的是高度个性化的条件（"X越高则Y"系列、"每X随机变成Y"系列），需要按技能单独实现。

### 已实现的 effect handler（rkrl/core/builtin_handlers.py）

| Handler | 用途 | 触发 hook | 来源示例 |
|---|---|---|---|
| `ef_apply_buff` | 施加 buff/debuff | on_after_damage | "敌方获得5层冻结" |
| `ef_apply_mark` | 施加印记（side-level） | on_after_damage | "敌方获得2层减速印记" |
| `ef_heal_pct_max_hp` | 按最大 HP 百分比回血 | on_after_damage | "回复20%生命" |
| `ef_gain_energy` | 回复能量 | on_after_damage | "自己回复2能量" |
| `ef_lose_energy` | 扣除能量 | on_after_damage | "失去6能量" |
| `ef_global_energy_cost_up` | 全技能能耗+N（v1 简化） | on_after_damage | "全技能能耗+1" |
| `ef_set_damage_reduction` | 设置减伤 | on_damage_calc | "减伤80%" |
| `ef_combo_count_set` | 设置连击次数 | on_damage_calc | "3连击" |
| `ef_stat_pct` | 属性百分比（转 stat_stages） | on_after_damage | "速度-30" |
| `ef_power_add` / `ef_power_mul` | 威力加/乘 | on_display_power | "威力+20" / "威力翻倍" |
| `ef_set_weather` | 设置天气 | on_after_damage | "天气改为暴风雪" |
| `ef_dispel_marks` | 驱散所有印记 | on_after_damage | "驱散敌方所有印记" |
| `ef_counter_interrupt` | 应对时打断 | on_counter | "应对状态：额外打断" |
| `ef_counter_power_mul` / `ef_counter_power_add` | 应对时威力乘/加 | on_counter | "应对状态：威力变为3倍" |
| `ef_steal_energy` | 偷取能量 | on_after_damage | "偷取敌方3能量" |
| `ef_dynamic_power_from_foe_energy_cost` | 威力=对手技能总能耗×N | on_display_power | "本技能威力等于...10倍" |
| `ef_dynamic_layers_from_foe_marks` | 层数=对手印记层数 | on_after_damage | "获得层数等于敌方印记层数" |
| `ef_double_foe_buff_layers` | 对手 buff 层数翻倍 | on_after_damage | "灼烧翻倍" / "减益层数翻倍" |
| `ef_hp_ratio_swap` | 与对手交换 HP 比例 | on_after_damage | "与敌方交换生命比例" |
| `ef_buff_swap` | 交换双方 buff/debuff | on_after_damage | "与敌方交换增益和减益" |
| `ef_double_self_combo` | 本次连击数翻倍 | on_damage_calc | "本次技能连击数翻倍" |
| `ef_set_fixed_energy_cost` | 设置固定能耗 | on_after_damage | "本技能能耗固定为4" |
| `ef_noop` | 元数据/占位 | 任意 | 关键词标记、复杂条件 fallback |

### 条件系统（rkrl/conditions.py）

effect 的 `params._condition` 字段用于运行时条件评估，由 `battle._fire_skill_effects` 在执行 handler 前检查。支持的条件类型：

| 条件 type | 含义 | 参数 |
|---|---|---|
| `foe_replaced_this_turn` | 敌方本回合替换过精灵 | — |
| `foe_has_freeze` | 敌方有冻结 debuff | — |
| `foe_has_buff` | 敌方有指定 buff | `buff_id` |
| `foe_has_mark` | 敌方有指定印记 | `mark_id` |
| `foe_energy_zero` | 敌方能量=0 | — |
| `foe_energy_lte` / `foe_energy_gte` | 敌方能量 ≤/≥ N | `n` |
| `self_hp_below` / `self_hp_above` | 自己 HP </> N% | `pct` |
| `foe_hp_below` | 敌方 HP < N% | `pct` |
| `foe_hp_full` | 敌方 HP 满 | — |
| `self_energy_zero` / `self_energy_lte` | 自己能量=0 / ≤N | `n` |
| `first_strike` / `after_strike` | 上回合先手/后手 | — |
| `counter_succeeded_last_turn` | 上回合应对成功 | — |
| `used_state_skill_last_turn` | 上回合用过状态技能 | — |
| `not_defended` | 本次攻击未被防御/应对 | — |
| `defeated_foe` | 本回合击败过对手精灵 | — |
| `weather_is` | 当前天气为 X | `weather` |
| `always` | 总是 | — |

组合条件：`{"and": [...]}` / `{"or": [...]}` / `{"not": {...}}`

### 状态追踪（BattleState.flags / .counters / SpriteRuntime 计数）

`resolve_turn` / `execute_switch` / `execute_skill` / `take_damage` / `forced_replace` 等关键事件点自动更新状态：

- **flags（per-turn，回合开始时自动 reset，旧值挪到 _last_turn）**：
  - `side_{0|1}_replaced_this_turn`
  - `side_{0|1}_first_strike_this_turn`
  - `side_{0|1}_counter_succeeded_this_turn`
  - `side_{0|1}_defeated_foe_this_turn`
- **counters（per-battle 累积）**：
  - `side_{0|1}_total_skills_used`
  - `side_{0|1}_total_kills`
- **SpriteRuntime 字段**：
  - `skills_used_count`（上场后使用技能次数）
  - `times_attacked`（被攻击次数）
  - `times_defeated_foe`（这只精灵累计击败次数）

### Buff/Debuff 字典（精灵级，切换消失）

```
buf_burn (燃烧/灼烧)     buf_poison (中毒)       buf_freeze (冻结/冰冻)
buf_paralysis (麻痹)     buf_sleep (睡眠)        buf_confuse (迷惑/混乱)
buf_cute_status (萌化)   buf_curse (诅咒)        buf_bleed (流血)
buf_fear (恐惧)          buf_amnesia (失忆)      buf_bind (束缚)
buf_petrify (石化)
```

### Mark 字典（side-level，切换不消失；wiki 核实）

来源：[TapTap 印记合辑](https://www.taptap.cn/moment/714503666702221607)。每方最多 1 正面 + 1 负面印记。

| 中文 | mark_id | polarity | 系别 | wiki 效果 |
|---|---|---|---|---|
| 中毒印记 | `mk_poison` | 负面 | 毒 | 回合结束受到毒系伤害 |
| 减速印记 | `mk_slow_down` | 负面 | 冰 | 速度-10 |
| 龙噬印记 | `mk_dragon_eat` | 正面 | 龙 | 释放 5 能耗技能时 +40% 攻击 |
| 迟缓印记 | `mk_sluggish` | 负面 | 地 | 后手攻击时本次威力+30% |
| 降灵印记 | `mk_spirit_down` | 负面 | 幽 | 换上场的精灵失去 1 点能量 |
| 风起印记 | `mk_wind_rise` | 正面 | 翼 | 先手攻击时本次威力+20% |
| 蓄电印记 | `mk_charge_electric` | 正面 | 电 | 入场首回合技能威力+10 |
| 湿润印记 | `mk_wet` | 正面 | 水 | 技能能耗-1 |
| 光合印记 | `mk_photosynthesis` | 正面 | 草 | 回合结束获得 1 能量 |
| **星陨印记** | `mk_starfall` | 负面 | 幻 | 造成伤害后消除所有层数，每层造成 30 威力魔法伤害 |
| 棘刺印记 | `mk_thorns` | 负面 | 普通 | 敌人入场时失去 6% 最大生命 |
| 攻击印记 | `mk_attack` | 正面 | 普通 | 威力提升 10% |
| 蓄势印记 | `mk_charging_posture` | 正面 | — | （别名/特殊）|

**注意**：CSV 中 "X层星陨" 不带"印记"字眼，但 wiki 核实为印记机制，parser 已优先按 mark 处理。

### 字段说明

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | string | `sk_NNNN` 四位编号 |
| `name` | string | 中文技能名 |
| `skill_type` | string | 18 种属性之一：`normal/grass/fire/water/light/ground/ice/dragon/electric/poison/bug/martial/wing/cute/ghost/dark/machine/illusion` |
| `damage_class` | string | `physical`（物攻）/ `magical`（魔攻）/ `status`（变化） |
| `tactic_class` | string | `attack` / `defense` / `state`（决定应对关系） |
| `power` | int | 威力（0 表示无伤害） |
| `energy_cost` | int | 能量消耗 |
| `hp_cost` | int | HP 消耗（v1 大多为 0） |
| `priority` | int | 先制度（v1 大多为 0，待补） |
| `can_counter` | bool | 是否能应对（根据描述含"应对"自动推断） |
| `combo_tag` | bool | 是否受连击影响（v1 全 false，待补） |
| `effects` | array | 副效果 hook 声明（v1 为空，待补） |
| `_description` | string | 中文效果描述（来自原 CSV） |
| `_source_spirit` | string | 所属精灵（v1 多为空） |

下划线开头的字段是元数据（`_index.json` 也会被 loader 跳过）。

### 属性分布（468 个技能）

| 属性 | 数量 | | 属性 | 数量 |
|---|---:|---|---|---:|
| 普通 | 78 | | 翼 | 22 |
| 火 | 35 | | 虫 | 22 |
| 草 | 31 | | 幻 | 19 |
| 地 | 29 | | 毒 | 19 |
| 恶 | 29 | | 幽 | 17 |
| 冰 | 28 | | 萌 | 17 |
| 水 | 27 | | 机械 | 16 |
| 电 | 25 | | 光 | 15 |
| 武 | 24 | | 龙 | 15 |

### 类别分布

- **damage_class**: 物攻 166 / 魔攻 127 / 变化 175
- **tactic_class**: 攻击 293 / 状态 130 / 防御 45
- **可应对**: 114 / 468（24%）

### 索引文件

- `_index.json`: `{skill_id: skill_name}` 的紧凑映射，供前端快速查询

## 精灵 (sprites/)

**5 只占位精灵**（待 Phase B 按真实数据重写）：
- `spr_ignis`（炽焰虎，火）
- `spr_torrent`（沧澜龟，水）
- `spr_verdant`（翠羽雀，草）
- `spr_voltaic`（雷霆豹，电）
- `spr_draco`（苍穹龙，龙/火）

每只精灵的 `learnable_skills` 当前是按主属性随机从前 5 个 attack 类技能填的——**仅用于跑通引擎，不代表真实游戏数据**。

## 特性 (abilities/)

6 个特性（待 Phase C 扩展）：
- `ab_blaze`（猛火）/ `ab_torrent`（激流）/ `ab_overgrow`（茂盛）：HP<1/3 时对应系技能 ×1.5
- `ab_intimidate`（威吓）：上场时对手攻击 -1
- `ab_volt_absorb`（蓄电）：电系免伤 + 回 25% HP
- `ab_multiscale`（多重鳞片）：上场获 30% 减伤 buff（3 回合）

## Buffs / Marks / Weathers

- 4 个示例 buff（燃烧/多重鳞片/连击增益/寄生）
- 2 个示例印记（祝福/诅咒）
- 1 个示例天气（晴天）

## TypeChart

`typechart.json` 是 18×18 单属性倍率表，来自用户提供图片 OCR + 双属性合成规则（双弱=3.0，双抗=0.25，一强一抗=1.0）。
