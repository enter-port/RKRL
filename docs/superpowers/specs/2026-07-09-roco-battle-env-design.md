# 洛克王国风格回合制对战环境 — 设计文档

- **日期**：2026-07-09
- **作者**：本会话产出
- **状态**：设计已与用户确认，待 spec review
- **仓库根目录**：`D:\博士\RKRL`

---

## 0. 设计目标与背景

构建一个**双模式**（强化学习训练 + 可玩 Web UI）的回合制对战环境，规则参考《洛克王国：世界》PVP。环境必须：

- 提供严格的 Gymnasium 接口用于 RL 训练（self-play / vs 规则 / vs 随机）
- 提供 Web UI 用于人类玩家对战与调试
- **确定性**：除"同速时出手随机"外，公式完全无随机；同 seed 可重现
- **可扩展**：新增战斗机制（特性、技能、状态、场地）不动核心循环

### 0.1 用户需求汇总

| # | 项目 | 决定 |
|---|---|---|
| 1 | 用途 | RL 训练 + 可玩，双模式 |
| 2 | 语言 | Python 核心 + TypeScript Web UI |
| 3 | 阵型 | 双方各 4 魔法值 / 1 背包 / 6 精灵 / 场上 1v1 |
| 4 | 切换 | 力竭补位 + 主动切换（占回合）|
| 5 | 伤害公式 | 洛克王国：世界公式 |
| 6 | 属性公式 | 生命/其他 分别由种族值/个体值/性格推导 |
| 7 | 战斗子系统 | 物/魔/变化、能力等级、增益/减益、印记、天气场地、连击 |
| 8 | 效果架构 | 事件驱动钩子 |
| 9 | 属性相克 | 完全参数化克制表 |
| 10 | 技能机制 | 不要 PP / 命中；要**先制度 + 能量值 + 聚能 + 应对循环** |
| 11 | 特性 | 被动 + 事件触发混合 |
| 12 | 初始状态 | 等级可配、参数全可调 |
| 13 | 数据集 | 完整 schema + 小型示例集；原作数据为版权资产，由用户自行导入 |
| 14 | RL 接口 | 完整 state/observation 记录；reward 默认 sparse（胜 1 / 负 0）|
| 15 | 前端 | Web UI 可玩可调试 |

### 0.2 来源参考

- 伤害公式：`https://rocopvp.tzrain.wiki/battle-use-guide`（用户提供的权威源）
- 公式细节经 OCR 提取并经用户确认
- 所有数值参数（99 层上限、STAB=1.5、能力等级 ±10%/层、无暴击）由用户在设计中显式确定

---

## 1. 整体架构

### 1.1 模块划分（Python 核心）

```
rkrl/                              # 仓库名（RocoKingdom RL）
├── core/                          # 纯 Python 战斗核心（无 IO 依赖）
│   ├── models.py                  # dataclass: Sprite/Ability/Skill/TypeChart
│   ├── formula.py                 # 公式：属性计算、伤害计算
│   ├── events.py                  # 事件枚举 + Hook 注册表 + Modifier 系统
│   ├── battle.py                  # 战斗状态机、回合推进、出手顺序
│   ├── effects/                   # 内置效果库
│   │   ├── buffs.py               # 增益/减益（燃烧/中毒/冰冻/能力升降）
│   │   ├── marks.py               # 正面/负面印记
│   │   ├── weather.py             # 天气/场地
│   │   ├── energy.py              # 能量值 + 聚能 + 应对触发
│   │   └── combo.py               # 连击 buff/debuff
│   └── registry.py                # 全局精灵/技能/特性注册表
├── data/                          # 数据资产（JSON，schema 严格校验）
│   ├── sprites/*.json
│   ├── abilities/*.json
│   ├── skills/*.json
│   ├── typechart.json
│   └── samples/                   # 示例数据（版权安全参考集）
├── env/                           # RL 包装层
│   ├── gym_env.py
│   ├── observation.py
│   ├── action.py
│   ├── reward.py
│   └── logger.py
├── api/                           # FastAPI 后端
│   ├── server.py
│   └── schemas.py
├── web/                           # TypeScript Web UI（独立 npm 包）
│   ├── src/
│   │   ├── api/client.ts
│   │   ├── components/
│   │   ├── store/
│   │   └── App.tsx
│   └── package.json
├── tools/
│   ├── importer.py                # 用户数据导入工具
│   └── replay.py                  # 对局回放命令行工具
├── tests/
│   ├── unit/
│   ├── property/
│   └── integration/
└── docs/
```

### 1.2 设计原则

1. **核心层零依赖**：`core/` 不依赖 gym/api/网络库；纯函数 + dataclass，便于 property-based test 和确定性回放
2. **事件驱动单一入口**：所有"非基础伤害"的效果（特性/技能副效果/状态/天气/道具）都通过事件总线注册；新增机制不动核心
3. **数据-逻辑分离**：所有精灵/技能/特性是数据（JSON）；引擎逻辑通用
4. **接口对称**：`env/` 与 `api/` 都只调 `core/battle.py` 统一接口；行为完全一致

### 1.3 关键依赖

- Python 3.11+、`gymnasium`、`pydantic` v2、`fastapi`、`uvicorn`、`pytest`、`hypothesis`、`numpy`
- TS：`react`、`vite`、`typescript`、`zustand`、`ws`

---

## 2. 数据模型与公式

### 2.1 核心数据模型（`core/models.py`，frozen）

```python
@dataclass(frozen=True)
class BaseStats:           # 六维种族值
    hp: int; atk: int; matk: int   # 体力/攻击/魔攻
    df: int; mdf: int; spd: int    # 防御/魔防/速度

@dataclass(frozen=True)
class Sprite:
    id: str                       # 全局唯一 id（如 "spr_001"）
    name: str
    types: tuple[str, ...]        # 1 或 2 个属性，引用 typechart
    base: BaseStats               # 种族值
    learnable_skills: tuple[str, ...]   # 可学技能 id（不含聚能，聚能自动加）
    selectable_abilities: tuple[str, ...]  # 可选特性 id
    default_ability: str
    nature: "Nature"              # 固定性格（每只精灵在数据里指定）
    iv_focus: tuple[str, ...]     # 个体值满维（最多 3 个，必须是 hp/atk/matk/df/mdf/spd）；
                                  # 这几维 IV = 10，其余 IV = 0

@dataclass(frozen=True)
class Ability:
    id: str
    name: str
    description: str
    hooks: tuple["HookSpec", ...]      # 事件触发 handler
    passive_modifiers: tuple["Modifier", ...]  # 进场即生效的修饰器

@dataclass(frozen=True)
class Skill:
    id: str
    name: str
    skill_type: str               # 引用 typechart 中的属性
    damage_class: Literal["physical","magical","status"]  # 物/魔/变化
    tactic_class: Literal["attack","defense","state"]     # 攻/防/状态（应对维度）
    power: int = 0                # 威力（变化类=0）
    energy_cost: int = 0          # 能量消耗
    hp_cost: int = 0              # 替代能量的体力消耗
    priority: int = 0             # 先制度
    can_counter: bool = False     # 是否带"应对"标记
    combo_tag: bool = False       # 是否受连击 buff/debuff 影响
    effects: tuple["EffectSpec", ...]  # 命中/应对触发的副效果

@dataclass(frozen=True)
class TypeChart:
    matrix: dict[str, dict[str, float]]  # source -> target -> 倍率
    def multiplier(self, atk_type, def_types) -> float: ...
```

### 2.2 战斗实例（runtime mutable）

```python
@dataclass
class SpriteRuntime:
    sprite: Sprite             # 引用定义
    level: int                 # ⚠️ PVP 公式（§2.3、§2.4）不含 level 项，此字段仅作元数据保留；
                              # BattleConfig 可设但不影响计算（"等级可配"指参数可调，PVP 公式无 level）
    iv: BaseStats              # 个体值：由 sprite.iv_focus 推导（focus 维 IV=10，其余 IV=0）
    nature: "Nature"           # 来自 sprite.nature（默认）；BattleConfig 可覆盖
    stats: BaseStats           # 公式算出的实际能力值
    hp: int
    energy: int                # 当前能量（默认起始10，上限10）
    stat_stages: dict[str,int] # 能力等级 -99~+99（atk/matk/df/mdf/spd；不含 hp）
    active_buffs: dict[str, "BuffInstance"]
    seen_skills: set[str]      # 已被对手侦察到的技能 id
    fainted: bool

@dataclass
class SideState:
    bag: list[SpriteRuntime]   # 6 只
    active_index: int
    magic_points: int          # 魔法值（默认 4）
    is_ai: bool
    positive_mark: "MarkInstance | None"   # 最多 1
    negative_mark: "MarkInstance | None"   # 最多 1

@dataclass
class BattleState:
    sides: tuple[SideState, SideState]
    weather: str | None
    weather_turns: int
    turn: int
    rng: Random                # 唯一随机源（同速随机等），seed 可控
    event_log: list[dict]      # 完整事件日志（observation 来源）
```

### 2.3 属性公式（`core/formula.py`）

来源：洛克王国：世界 PVP 公式（用户提供）。

```
生命 = [1.7 × 种族值 + 0.85 × 个体值 + 70] × (1 + 性格修正) + 100
其他 = [1.1 × 种族值 + 0.55 × 个体值 + 10] × (1 + 性格修正) + 50
性格修正 ∈ {0, +0.2, -0.1}
```

向下取整。

### 2.4 伤害公式

```
damage = ⌊ atk / df × 0.9 × displayed_power × stat_stage_buff
            × stab × type_multiplier × weather_mod
            × (1 - damage_reduction) × combo_count ⌉

封顶 99999
```

**各项说明：**

| 项 | 计算 | 备注 |
|---|---|---|
| `displayed_power` | `power × counter_mult + power_bonus` | `counter_mult` 由应对触发；`power_bonus` 由特性/hook 累加 |
| `stat_stage_buff` | `(1 + 0.1·max(0,atk_↑) + 0.1·max(0,df_↓)) / (1 + 0.1·max(0,atk_↓) + 0.1·max(0,df_↑))` | 能力等级 ±99，每层 ±10% |
| `stab`（本系加成） | `1.5` 当 `skill_type ∈ user.types` 否则 `1.0` | |
| `type_multiplier` | 参数化克制表查表（见 `data/typechart.json`）；双属性按 `multi_type_rules` 合成：双弱点 = **3.0**、双抗 = **0.25**、一强一抗 = **1.0**，其余（含 1.0）按倍率相乘 | |
| `weather_mod` | 由天气 handler 注入 | 默认 1.0 |
| `damage_reduction` | 多个减伤效果**乘算**：`(1-r1)·(1-r2)…` | |
| `combo_count` | 受连击 buff/debuff 影响；只有 `combo_tag=True` 的技能受影响 | |

**关键去除项（用户明确）**：
- 无暴击（`不稳定加成` 恒为 1）
- 无命中（默认必中）
- 无 PP 限制

**唯一随机源**：同速时出手顺序（`rng` 决定，seed 可控）。

**魔法技能的属性选择规则**（明确化）：
- `damage_class == "physical"` 时：用 `atk` vs 目标 `df`
- `damage_class == "magical"` 时：用 `matk` vs 目标 `mdf`
- `damage_class == "status"` 时：不造成威力伤害（公式不适用）
- 能力等级代入 `stat_stage_buff` 时按上述规则选用对应的攻/防属性等级

**聚能技能的定位**：
- 聚能（`sk_gather`）是系统内置技能，**所有精灵都自动拥有**
- `tactic_class = "state"`，`damage_class = "status"`，`energy_cost = 0`
- 效果：自身能量 +5（通过 hook 实现）
- 占用一个技能槽位（计入 `MAX_SKILLS_PER_SPRITE`）
- 能被 attack 类技能应对（被应对时不回复能量）

### 2.5 数据校验

所有 JSON 加载时用 Pydantic 校验。违规则启动报错，例：
- 能力值非负
- `skill_type` 必须在 `typechart` 里
- `ability_ids` 必须存在
- `can_counter=True` 的技能必须 `tactic_class ∈ {attack, defense, state}`

---

## 3. 战斗引擎与效果系统

### 3.1 战斗状态机

```
INTRO → TURN_START → ACTION_SELECT → ACTION_RESOLVE → TURN_END → (回 TURN_START 或 END)
```

| 阶段 | 触发事件 | 干什么 |
|---|---|---|
| INTRO | `on_battle_start` | 双方派首只、特性进场钩子、初始能量 10、魔力 4 |
| TURN_START | `on_turn_start` `on_buff_tick` `on_mark_tick` | 天气扣减、增益/减益每回合结算、印记结算 |
| ACTION_SELECT | — | 双方同时提交动作（用技能/主动切换）|
| ACTION_RESOLVE | `on_before_action` `on_after_action` | 按 3.2 裁定顺序依次执行；触发应对 |
| TURN_END | `on_turn_end` | 持续效果结算、聚能、回合 +1 |
| 力竭 | `on_faint` | 扣魔力值（特性可改）→ 强制换人；魔力=0 结束 |

### 3.2 出手顺序

统一动作队列，按优先级**降序**裁定：

1. **主动切换永远最先**（用户决定：主动切换无视速度与先制度，永远先生效；与宝可梦机制一致）
   - 双方都主动切：按速度裁定谁先切（快的先切，含入场效果触发）；若同速则随机
   - 一方切、一方用技能：切方先切，攻方后手；攻方的技能打在新上场的精灵上
2. **技能先制度**（priority 大的先；仅当双方都没主动切换时进入此层）
3. **应对必先**（仅当双方都用技能且触发应对时，应对方先）
4. **速度**（场上精灵实际速度，含能力等级与特性 modifier）
5. **同速随机**（`rng`，seed 可控）

> 注意：力竭后的**强制补位**不算主动切换，发生在 ACTION_RESOLVE 末尾，不参与上面裁定。

### 3.3 应对系统

```python
COUNTER_MAP = {
    ("attack",  "state")   : True,   # 攻击 应对 状态
    ("state",   "defense") : True,   # 状态 应对 防御
    ("defense", "attack")  : True,   # 防御 应对 攻击
}
```

**触发条件**（同时满足）：
1. 防守方技能的 `tactic_class` ∈ COUNTER_MAP 的 key
2. 进攻方技能的 `tactic_class` 是对应被应对的类
3. **防守方技能带 `can_counter=True` 标记**

**触发效果**：
- 防守方**必先手**（即便先制度低、速度慢）
- 防守方技能 `effects` 中标 `on_counter` 的副效果触发；否则只有基础伤害/效果
- **打断**：若 `on_counter` effects 中含 `interrupt_target`，则**被应对方的技能完全不执行**（但其能量仍按原计划消耗、回合仍占用）

> 注意：应对是相互判断。例如双方都用"攻击"，且都带 `can_counter`，则都没人被应对（因为攻应对状、不是攻应对攻）。

### 3.4 事件系统（`core/events.py`）

```python
class Event(str, Enum):
    ON_BATTLE_START    = "on_battle_start"
    ON_TURN_START      = "on_turn_start"
    ON_BEFORE_ACTION   = "on_before_action"
    ON_DISPLAY_POWER   = "on_display_power"
    ON_DAMAGE_CALC     = "on_damage_calc"
    ON_AFTER_DAMAGE    = "on_after_damage"
    ON_AFTER_HIT       = "on_after_hit"
    ON_BUFF_APPLIED    = "on_buff_applied"
    ON_BUFF_TICK       = "on_buff_tick"
    ON_BUFF_REMOVED    = "on_buff_removed"
    ON_MARK_APPLIED    = "on_mark_applied"
    ON_MARK_TICK       = "on_mark_tick"
    ON_MARK_REMOVED    = "on_mark_removed"
    ON_SWITCH_IN       = "on_switch_in"
    ON_SWITCH_OUT      = "on_switch_out"
    ON_FAINT           = "on_faint"
    ON_TURN_END        = "on_turn_end"
    ON_BATTLE_END      = "on_battle_end"

@dataclass
class HookSpec:
    event: Event
    handler_ref: str           # 引用 handler 函数（按 id 注册）
    priority: int = 0
    condition: "Condition | None" = None

class EventBus:
    def register(self, event, handler, priority=0): ...
    def fire(self, event, ctx) -> None: ...
```

**Handler 协议**：
- 接收一个 mutable `EventContext`（包含 `battle_state`、`subject`、`target`、`payload`）
- 通过修改 ctx 字段产生副作用
- 必须声明 `reads` / `writes` 字段（用于检测冲突）

### 3.5 Modifier 系统（被动特性的实现方式）

被动特性注册成 Modifier，挂在 runtime 上。**v1 必须支持以下 8 个 target 字段**（用户确认）：

```python
@dataclass
class Modifier:
    target: Literal[
        "energy_max",            # 能量上限
        "energy_init",           # 初始能量
        "magic_cost_on_faint",   # 力竭时魔力值损耗
        "power_bonus",           # 技能威力加成
        "damage_reduction",      # 减伤
        "speed",                 # 速度
        "type_immunity",         # 属性免疫
        "stat_stage_cap",        # 能力等级上限
    ]
    op: Literal["add", "mul", "override", "immune"]
    value: float
    condition: callable | None
    priority: int = 0
```

战斗中任何读取这些值的地方都过 `get_modified(base, target)`，让 modifier 链生效。

**Modifier 应用顺序**（文档约定）：
1. `override`（最后写入胜出）
2. `mul`（按 priority 顺序相乘）
3. `add`（按 priority 顺序累加）

> 其他 modifier target（如 `accuracy`、`energy_regen` 等）v1 不支持，后续版本按需扩展。

### 3.6 Buff/Debuff 系统

**重要：v1 引擎不内置任何具体减益/增益效果（如燃烧/中毒/冰冻的具体数值），完全由数据 JSON 驱动。** 引擎只提供框架：BuffInstance 数据结构、ON_BUFF_APPLIED/TICK/REMOVED 事件、切换清除规则、层数全局上限。

```python
@dataclass
class BuffInstance:
    buff_id: str                # "burn"/"poison"/"freeze"/"atk_up"/... 由数据定义
    polarity: Literal["buff", "debuff"]
    layers: int                 # 当前层数
    max_layers: int             # 该 buff 的上限
    persistent_on_switch: bool  # 由数据决定（如冰冻=True）
    expires_in: int | None      # 回合数；None=永久
    hooks: list[HookSpec]       # 由数据决定具体效果（扣血/降能力/...）
```

- 全局上限常量：`CONFIG_MAX_BUFF_LAYERS = 99`（可在 config 覆盖；单个 buff 的 `max_layers` 不能超过此值）
- 挂在 `SpriteRuntime.active_buffs: dict[str, BuffInstance]`，按 `buff_id` 去重
- 切换时遍历，`persistent_on_switch=False` 的清除
- `ON_BUFF_TICK` 在 TURN_START 触发；具体扣血/效果由各 buff 自己的 hooks 实现
- 不同 buff/debuff 可共存（按 id 分桶）

### 3.7 印记系统

**重要：v1 引擎不内置任何具体印记效果，完全由数据 JSON 驱动。** 引擎只提供框架：MarkInstance 数据结构、ON_MARK_APPLIED/TICK/REMOVED 事件、同极性顶替规则、每方 1 正 1 负上限。

```python
@dataclass
class MarkInstance:
    mark_id: str
    polarity: Literal["positive", "negative"]
    hooks: list[HookSpec]
    applied_turn: int
    expires_in: int | None      # None=永久
```

- 挂在 `SideState`：`positive_mark` / `negative_mark` 各最多 1
- `ON_MARK_APPLIED`：若同极性已有印记，**直接顶替**（先触发旧印记的 `ON_MARK_REMOVED`）
- 切换精灵**不影响**印记
- 部分技能 effect 写 `remove_mark: "positive" | "negative" | "all"`

### 3.8 连击系统（combo）

由 §2.4 公式中 `combo_count` 项实现：

- `combo_count` 默认 = 1
- **先加后乘**：`combo_count = (1 + Σadditive) × Πmultiplicative`
  - additive 类 buff（如"连击+1"）按层数累加进 `Σadditive`
  - multiplicative 类 buff（如"连击×1.5"）累乘进 `Πmultiplicative`
- 只有 `combo_tag=True` 的技能才受 `combo_count` 影响；其他技能按 `combo_count = 1` 计算
- 连击 buff/debuff 是普通 BuffInstance（§3.6），由数据决定 additive / multiplicative
- 每次伤害计算时 `ON_DAMAGE_CALC` 事件可挂 handler 改写 `ctx.combo_count`
- 最终 `combo_count` 向下取整后参与伤害计算

### 3.9 终止条件与判胜

**正常胜利**：一方魔力值归零（≤ 0），另一方胜利。

**同时力竭**：同一 ACTION_RESOLVE 中双方场上精灵都力竭 → **双方各扣 1 点魔力值**（特性可改）。
- 若因此双方魔力值同时归零 → **判为平局**（rare case）
- 若仅一方归零 → 另一方胜

**回合上限**：达到 **50 回合** 未分胜负时，按双方**剩余 HP% 总和**判胜：
- HP% 总和高者胜
- HP% 总和相同 → 平局
- HP% 计算：`(sum(精灵.hp) / sum(精灵.max_hp))` 对双方分别算

**同时触发多种终止**的优先级：
1. 双方魔力值都 ≤ 0 → 平局
2. 一方魔力值 ≤ 0 → 该方负
3. 50 回合上限 → HP% 判胜
4. 其他 → 继续对战

### 3.10 添加新机制的代价

新增一个机制（如"后续会有更多类似连击的效果"）只需：
1. 若是新事件 → `Event` 枚举加一项、引擎对应位置 `fire()` 一次
2. 写一个 handler 注册到该事件
3. 数据 JSON 里引用这个 handler

**核心战斗循环不需要改**。

---

## 4. RL 接口与 Web API

### 4.1 Gymnasium 接口（`env/gym_env.py`）

```python
class RocoBattleEnv(gym.Env):
    def __init__(self, config: BattleConfig, reward_fn: RewardFn | None = None): ...
    def reset(self, *, seed=None, options=None) -> tuple[Obs, dict]: ...
    def step(self, action: Action) -> tuple[Obs, float, bool, bool, dict]: ...
    def render(self, mode="text") -> None: ...
    def action_mask(self) -> np.ndarray: ...
    def get_transition_log(self) -> list[Transition]: ...
```

### 4.2 Action 空间

```python
@dataclass(frozen=True)
class Action:
    kind: Literal["skill", "switch"]
    index: int          # skill: 技能在精灵技能表里的索引（含聚能）
                        # switch: 目标精灵在背包里的索引（0~5）
```

**离散编码**：
- `action_space.n = MAX_SKILLS_PER_SPRITE + n_bag_slots`（例：8 技能槽 + 6 切换槽 = 14）
- `MAX_SKILLS_PER_SPRITE` 是全局常量（默认 8），覆盖所有精灵的最大技能数（含聚能）
- 每只精灵实际可用技能数可能更少，未占用的槽位在 `action_mask` 中恒为 `False`
- 这样保证 Gymnasium 的 `Discrete` 空间大小在一场对局中固定
- 非法动作（能量不足、力竭精灵等）通过 `action_mask()` 屏蔽；配合 SB3 `MaskablePPO`

**双方同时决策**：
- `step()` 内部维护"等待双方动作 → 一起 resolve"
- self-play 模式：两个 agent 共享 env；单 agent 模式：对手动作由内置 policy 给出

### 4.3 Observation（结构化，无图像）

**对手信息可见性（核心侦察机制）**：
- **场上精灵**：id、hp%、能量、能力等级、buff/debuff、印记
- **背包精灵**：id、hp%、能量、**已使用过的技能**（`seen_skills`）；未上场/未使用过的技能**不可见**
- 双方魔力值、天气、印记、回合计数均可见

**结构示例**：
```python
{
  "self": {
    "magic_points": float,        # 0~1 (÷4)
    "active": {
      "sprite_id": one_hot,
      "hp_ratio": float,
      "energy": float / 10,
      "stat_stages": {atk,matk,df,mdf,spd} → ÷99,   # -1~1
      "buffs": multihot(buff_id × layer/max),
      "seen_skills": multihot,
    },
    "bag": [{sprite_id, hp_ratio, energy, seen_skills} × 6],
  },
  "opp": { ... 同上 ... },
  "field": {
    "weather": one_hot,
    "positive_mark_self": one_hot, "negative_mark_self": one_hot,
    "positive_mark_opp": one_hot, "negative_mark_opp": one_hot,
    "turn": float,
  }
}
```

**侦察机制**：
- 每只精灵有 `seen_skills: set[skill_id]`，初始为空
- 每次使用技能加入 `seen_skills`
- Observation 里技能只暴露 `seen_skills`；逼迫 agent 学信息战

### 4.4 Reward 系统（可插拔）

```python
class RewardFn(Protocol):
    def __call__(self, transition: Transition, state: BattleState) -> float: ...

class SparseReward:        # 默认：进行中 0；胜利 +1；失败 0；**平局 0**（按 §3.9 平局规则）
class ShapingReward:       # 可选；以下组件默认全关，可单独开关
    # 组件清单：
    damage_diff: bool          # 双方造成伤害差
    hp_ratio_diff: bool        # 双方剩余 HP% 差
    magic_points_diff: bool    # 双方剩余魔力值差
    energy_advantage: bool     # 双方场上能量优势
    weights: dict[str, float]  # 各组件权重
class CustomReward:        # 用户传 callable
```

**默认安装**：`SparseReward`。ShapingReward 同时提供，但默认全关；用户训练时可启用单个组件并配置权重。

### 4.5 Transition Log

每一步记录 `(state_before, action_self, action_opp, events, reward, state_after, done)`，落盘成 JSONL 或 `.pkl`，用于：
- 离线训练 / 行为克隆
- 回放调试
- Web UI 的"对局回放"功能

### 4.6 action_mask 详细规则

| 动作 | 屏蔽条件 |
|---|---|
| 用技能 X | 当前能量 < `energy_cost` 且 `hp_cost == 0` |
| 用技能 X | 该技能被自身封印效果屏蔽（部分状态/印记可能禁用某类技能）|
| 切换到精灵 i | 精灵 i 已力竭 |
| 切换到精灵 i | 精灵 i 就是当前场上精灵 |
| 切换（任何）| 当前处于力竭强制补位阶段 |

**实现**：
```python
def action_mask(self) -> np.ndarray:
    mask = np.zeros(self.action_space.n, dtype=bool)
    active = self.state.sides[self.side].active
    for i, skill in enumerate(active.skills):
        if (active.energy >= skill.energy_cost or skill.hp_cost > 0) \
                and not self._is_skill_disabled(active, skill):
            mask[i] = True
    for i, sprite in enumerate(self.state.sides[self.side].bag):
        if not sprite.fainted and i != self.state.sides[self.side].active_index:
            mask[len(active.skills) + i] = True
    return mask
```

### 4.7 Web API（`api/server.py`）

| 模式 | 用途 | 协议 |
|---|---|---|
| REST | 配置、查数据、加载队伍 | HTTP JSON |
| WebSocket | 实时对战、状态推送 | WS 事件流 |

**关键端点**：
```
POST /api/battle/create          创建对局（传双方队伍配置）
GET  /api/battle/{id}            查当前状态
WS   /api/battle/{id}/stream     订阅事件流
POST /api/battle/{id}/action     提交动作（REST 备选）
GET  /api/data/sprites           浏览数据
POST /api/replay/{log_id}        加载历史对局回放
```

**WebSocket 消息协议（JSON）**：
```typescript
// 服务端 → 客户端
{ type: "state", state: BattleSnapshot, turn: int, state_hash: str }
{ type: "event", event: BattleEvent }
{ type: "action_request", side: "p1"|"p2", legal_actions: int[] }
{ type: "battle_end", winner: "p1"|"p2" }

// 客户端 → 服务端
{ type: "action", action: {kind:"skill"|"switch", index:int} }
{ type: "sync_request" }    // 客户端怀疑状态错位时请求全量快照
{ type: "ping" }
```

每条消息带 `turn` 和 `state_hash`，客户端发现不一致就请求全量快照。

### 4.8 TS 客户端

```typescript
class BattleClient {
    connect(battleId: string): Promise<void>
    onState(handler: (s: BattleSnapshot) => void): void
    onActionRequest(handler: (legal: number[]) => void): void
    submitAction(a: Action): void
    requestSync(): void
    disconnect(): void
}
```

**UI（React + Zustand）**：
- 主界面：双方魔力值、背包缩略图、场上精灵大图（emoji/插画占位）、HP/能量条、能力等级图标、印记槽
- 行动栏：技能按钮（带能量灰显）+ 切换按钮 + 聚能按钮
- 战斗日志：滚动事件流
- 调试面板（开发模式）：实时 BattleState JSON

---

## 5. 数据集、测试与风险

### 5.1 数据 Schema

**`data/sprites/{id}.json`**
```json
{
  "id": "spr_dragoon",
  "name": "烈焰龙",
  "types": ["fire", "dragon"],
  "base": {"hp": 90, "atk": 110, "matk": 80, "df": 70, "mdf": 70, "spd": 95},
  "learnable_skills": ["sk_dragon_claw", "sk_flamethrower", "sk_firefang"],
  "default_ability": "ab_blaze",
  "selectable_abilities": ["ab_blaze", "ab_intimidate"],
  "nature": {"name": "孤独", "up": "atk", "down": "df"},
  "iv_focus": ["atk", "spd", "hp"]
}
```
> 注：聚能（`sk_gather`）不写在 learnable_skills 里，引擎自动注入。

**`data/skills/{id}.json`**
```json
{
  "id": "sk_flamethrower",
  "name": "喷射火焰",
  "skill_type": "fire",
  "damage_class": "magical",
  "tactic_class": "attack",
  "power": 90,
  "energy_cost": 3,
  "priority": 0,
  "can_counter": true,
  "combo_tag": false,
  "effects": [
    {"hook": "on_after_damage", "handler": "ef_maybe_apply_buff",
     "params": {"buff_id": "burn", "chance_per_layer": 0.1, "layers": 1}}
  ]
}
```

**`data/abilities/{id}.json`**
```json
{
  "id": "ab_blaze",
  "name": "猛火",
  "description": "HP < 1/3 时火系技能威力 +50%",
  "passive_modifiers": [],
  "hooks": [
    {"event": "on_display_power",
     "handler": "ef_blaze_boost",
     "condition": {"self_hp_below": 0.33, "skill_type": "fire"},
     "params": {"power_bonus_mul": 0.5}}
  ]
}
```

**`data/typechart.json`**（已由用户提供，详见 `D:\博士\RKRL\data\typechart.json`）
- 18 个属性：normal/grass/fire/water/light/ground/ice/dragon/electric/poison/bug/martial/wing/cute/ghost/dark/machine/illusion
- 单属性查表（matrix[source][target] → 倍率）
- 双属性按 `multi_type_rules` 合成：双弱点 3.0、双抗 0.25、一强一抗 1.0、其余按倍率相乘

### 5.2 内置示例数据集

**关于原作完整数据**：洛克王国精灵/技能/特性的完整数据库是腾讯版权资产，本仓库**不**抓取或重制。但会提供：

- **`data/samples/`**：5 只代表性精灵（覆盖 4+ 属性、物理/魔法/变化都有、含 1 双属性），每只 4 个技能（3 普通技 + 聚能），共 ~20 个技能、~6 个特性。足以验证所有战斗机制
- **`data/typechart.json`**：完整 18+ 系属性相克表（公开规则，不构成版权问题）
- **数据导入工具** `tools/importer.py`：从 CSV / JSON 批量导入；schema 校验失败时给出具体错误位置
- **模糊数据生成器** `tools/fuzzer.py`：随机生成精灵/技能/特性覆盖各种边界（测试用）

### 5.3 测试策略

**三层测试：**

1. **单测（`tests/unit/`）**
   - 公式：`compute_stat` / `compute_damage` 边界值（极端能力等级、零防御、上限 99999）
   - 数据校验：非法 JSON 必须报错
   - 应对映射：所有 (攻,状)/(状,防)/(防,攻) 组合
   - Modifier 链：override > mul > add 顺序

2. **Property-based 测试（`tests/property/`，用 hypothesis）**
   - **公式不变式**：伤害 ∈ [0, 99999]，buff 层数 ∈ [0, MAX]
   - **状态机不变式**：任意合法动作序列后，state 始终满足 HP ≥ 0、能量 ∈ [0, MAX]、魔力值 ≥ 0
   - **回放确定性**：同 seed + 同动作序列 → 完全相同的 state

3. **集成测（`tests/integration/`）**
   - 完整对战脚本（vs 随机 AI / vs 规则 AI），跑 100 局不崩
   - RL 环境的 `reset/step/action_mask` 循环
   - WebSocket 端到端：模拟客户端连上、提交动作、收到事件
   - **黄金回放测试**：手工标注的几个对局，记录每步 state，CI 上对比，防止重构破坏行为

### 5.4 关键实施风险

| 风险 | 影响 | 缓解 |
|---|---|---|
| **应对必先**与先制度/速度的交互边界多 | 出手顺序 bug | 单测覆盖所有组合；黄金回放锁定行为 |
| **同速随机**破坏 RL 可复现性 | 同 seed 不同结果 | `rng` 严格注入；始终随机（同 seed 可复现）。self-play 训练时通过随机分配 P1/P2 角色打破对称 |
| **事件钩子执行顺序**导致副作用不可预测 | 同一事件多 handler 时结果不稳定 | 用 `priority` 显式排序；handler 必须声明 `reads/writes` 字段 |
| **Modifier 链**顺序敏感（add/mul/override） | "能量上限 +5" 与 "能量上限 ×1.5" 谁先？ | 文档约定顺序：override > mul > add；modifier 有 priority |
| **Web UI 状态同步**（WS 消息丢失/乱序） | 玩家看到错位状态 | 每条消息带 `turn` 和 `state_hash`；客户端发现不一致就请求全量快照 |
| **可扩展性陷阱**：未来加机制时容易绕过事件系统 | 引擎被悄悄污染 | 静态检查：`core/` 不能直接 import 具体技能/特性，只能从 registry 读取 |
| **示例数据不全面**导致测试盲区 | 真实数据导入后才暴露 bug | 提供"模糊数据生成器"覆盖各种边界 |

### 5.5 可观测性 / 调试

- `BattleState` 每步序列化为 JSONL 落盘（`logs/battle_{id}.jsonl`）
- `tools/replay.py` 命令行：`python -m rkrl.tools.replay logs/battle_xxx.jsonl` 步进查看
- Web UI 调试面板实时显示 state JSON
- 关键操作（伤害计算、应对触发、能力等级变化）打 `DEBUG` 日志，可按 topic 过滤

---

## 6. 范围与非目标

### 6.1 在范围内（v1）
- 1v1 单精灵在场，双方各 6 只背包、4 魔法值
- 完整伤害/属性公式
- 物/魔/变化、攻/防/状态双维度分类
- 应对循环（猜拳博弈）
- 能量值 + 聚能
- 能力等级 ±99、增益/减益、印记（正负各 1）
- 天气/场地
- 连击 buff/debuff（受 combo_tag 影响）
- Gymnasium 接口 + action_mask + sparse reward
- FastAPI WebSocket 后端 + React Web UI
- 5 只示例精灵 + 完整 typechart + 数据导入工具
- 三层测试 + 黄金回放

### 6.2 不在范围内（v1，可后续迭代）
- 双打（2v2 同场）
- 道具系统
- 完整原作精灵/技能/特性数据库（用户自行导入）
- 训练好的 baseline 模型（仅提供 env，训练脚本不在 v1）
- 移动端 App
- 国际化（v1 仅中文）

---

## 7. 开放问题（实施阶段解决）

以下问题不阻塞 spec 通过，但在实施计划阶段需要细化：

1. **示例减益/印记/天气效果**：v1 引擎不内置具体效果（纯数据驱动）。示例数据集里会包含 1~2 个示例作为框架验证（具体数值由实施期决定）：
   - 减益：1 个燃烧类（每层按最大 HP % 扣血）、1 个能力等级 buff
   - 印记：1 个正面印记、1 个负面印记
   - 天气：1 个示例天气（如某属性威力加成）
2. **聚能技能的细节**：已确认聚能属于 state 类、能被 attack 应对、被应对时**仍回能量**（除非应对效果含 `interrupt_target`，则被打断方聚能完全不执行）。
3. **能量值起始与上限**：默认 10/10；可通过特性 modifier（`energy_max`/`energy_init`）修改。
4. **self-play 训练时的对称性打破**：始终随机（同 seed 可复现）下，self-play 通过在 `reset()` 时随机分配 P1/P2 角色打破对称。
5. **typechart**：✅ 已由用户提供（`D:\博士\RKRL\data\typechart.json`），18 系属性 + 双属性合成规则。
6. **默认等级/IV/性格**：✅ 已确认
   - 等级：默认 100（满级），BattleConfig 可覆盖
   - 性格：每只精灵在数据里指定固定 nature
   - 个体值：每只精灵在数据里指定 `iv_focus`（最多 3 维），这 3 维 IV=10，其余 IV=0；IV 上限为 10
7. **示例精灵/技能/特性数据**：实施期由开发者（我）设计 5 只精灵、~20 技能、~6 特性覆盖所有机制。
8. **出手顺序的"主动切换永远先"**：✅ 已确认（用户决定）。

---

**设计文档结束**
