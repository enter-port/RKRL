# RKRL 数据集说明

## 技能 (skills/)

共 **468 个技能**，数据来源：[`ColinHong10/NRC_AI`](https://github.com/ColinHong10/NRC_AI) 的 `data/skills_all.csv`。

每个技能一个 JSON 文件 `sk_NNNN.json`，格式：

```json
{
  "id": "sk_0001",
  "name": "放晴",
  "skill_type": "light",
  "damage_class": "status",
  "tactic_class": "state",
  "power": 0,
  "energy_cost": 0,
  "hp_cost": 0,
  "priority": 0,
  "can_counter": true,
  "combo_tag": false,
  "effects": [],
  "_description": "光系技能威力永久+40%，应对防御：改为永久+80%。",
  "_source_spirit": ""
}
```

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
