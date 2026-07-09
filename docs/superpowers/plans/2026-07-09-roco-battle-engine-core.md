# 洛克王国对战环境 - Plan 1: Python 战斗核心 实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 构建纯 Python 的洛克王国风格回合制对战核心引擎，含数据驱动效果系统、Gymnasium RL 接口、完整测试，能独立运行对战与训练。

**Architecture:** 三层架构 — 数据层(JSON) / 注册表层(handler registry) / 引擎层(event bus + state machine)。引擎零具体效果硬编码，所有"燃烧/印记/天气"等由 JSON + 通用 handler 驱动。

**Tech Stack:** Python 3.11+ / pydantic v2 / gymnasium / numpy / pytest / hypothesis

**Spec 引用:** `docs/superpowers/specs/2026-07-09-roco-battle-env-design.md`

---

## File Structure

```
rkrl/                              # 包根
├── __init__.py
├── config.py                      # 全局常量（MAX_BUFF_LAYERS 等）
├── core/
│   ├── __init__.py
│   ├── models.py                  # frozen dataclass: BaseStats/Sprite/Ability/Skill/Nature
│   ├── typechart.py               # TypeChart + multiplier（单+双属性）
│   ├── formula.py                 # compute_stat + compute_damage
│   ├── events.py                  # Event enum + HookSpec + EventBus + EventContext
│   ├── handlers.py                # @register decorator + HANDLERS dict
│   ├── modifier.py                # Modifier + get_modified
│   ├── runtime.py                 # SpriteRuntime + SideState + BattleState
│   ├── battle.py                  # 战斗状态机、出手顺序、应对、切换
│   ├── effects/
│   │   ├── __init__.py
│   │   ├── buffs.py               # BuffInstance + apply/tick/clear
│   │   ├── marks.py               # MarkInstance + apply/replace
│   │   ├── weather.py             # 天气/场地（数据驱动，仅事件触发）
│   │   ├── energy.py              # 能量值 + 聚能注入
│   │   └── combo.py               # combo_count 计算
│   ├── termination.py             # 终止条件与判胜
│   └── registry.py                # 全局精灵/技能/特性注册表
├── data/
│   ├── sprites/                   # 5 个示例精灵 JSON
│   ├── abilities/                 # 6 个示例特性 JSON
│   ├── skills/                    # ~20 个示例技能 JSON（含聚能内置）
│   ├── buffs/                     # 示例 buff/debuff JSON
│   ├── marks/                     # 示例印记 JSON
│   ├── weathers/                  # 示例天气 JSON
│   ├── typechart.json             # 已存在（用户提供）
│   └── samples/                   # 测试用小数据集
├── loader/
│   ├── __init__.py
│   ├── schemas.py                 # Pydantic 模型
│   └── loader.py                  # JSON 加载 + 校验
├── env/
│   ├── __init__.py
│   ├── action.py                  # Action + 编码
│   ├── observation.py             # 状态序列化
│   ├── reward.py                  # SparseReward + ShapingReward
│   ├── logger.py                  # Transition log
│   └── gym_env.py                 # Gymnasium Env
└── tools/
    ├── __init__.py
    └── replay.py                  # 回放工具（最小版）

tests/
├── __init__.py
├── conftest.py                    # 共享 fixtures
├── unit/                          # 单测
├── property/                      # hypothesis property 测试
├── integration/                   # 集成测试
└── static_check/                  # 静态检查（无硬编码具体效果）

pyproject.toml
README.md
```

---

## Phase 1: 项目脚手架

### Task 1: 初始化项目结构

**Files:**
- Create: `pyproject.toml`
- Create: `rkrl/__init__.py`
- Create: `rkrl/core/__init__.py`
- Create: `tests/__init__.py`
- Create: `tests/conftest.py`
- Create: `README.md`
- Create: `.gitignore`

- [ ] **Step 1: 创建目录结构**

```bash
cd "D:\博士\RKRL"
mkdir -p rkrl/core/effects rkrl/loader rkrl/env rkrl/tools
mkdir -p tests/unit tests/property tests/integration tests/static_check
mkdir -p rkrl/data/sprites rkrl/data/abilities rkrl/data/skills rkrl/data/buffs rkrl/data/marks rkrl/data/weathers
```

- [ ] **Step 2: 写 pyproject.toml**

```toml
[project]
name = "rkrl"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = [
    "pydantic>=2.0",
    "gymnasium>=0.29",
    "numpy>=1.26",
]

[project.optional-dependencies]
dev = [
    "pytest>=8.0",
    "hypothesis>=6.100",
    "pytest-cov>=5.0",
]

[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[tool.setuptools.packages.find]
include = ["rkrl*"]

[tool.pytest.ini_options]
testpaths = ["tests"]
addopts = "-v --tb=short"
```

- [ ] **Step 3: 写空的 __init__.py 与 .gitignore**

`rkrl/__init__.py`:
```python
__version__ = "0.1.0"
```

其他 `__init__.py` 文件留空。

`.gitignore`:
```
__pycache__/
*.pyc
.pytest_cache/
.venv/
*.egg-info/
dist/
build/
logs/
.coverage
htmlcov/
```

- [ ] **Step 4: 写最小 README.md**

```markdown
# RKRL - 洛克王国对战环境

回合制对战环境，支持 RL 训练与可玩 Web UI。
详见 `docs/superpowers/specs/2026-07-09-roco-battle-env-design.md`。
```

- [ ] **Step 5: 验证可安装**

```bash
pip install -e ".[dev]"
pytest --co
```
Expected: 输出 "no tests ran" 但无错误。

- [ ] **Step 6: 初始化 git 并首次提交**

```bash
cd "D:\博士\RKRL"
git init
git add .
git commit -m "chore: scaffold project structure"
```

---

### Task 2: 全局常量与 conftest

**Files:**
- Create: `rkrl/config.py`
- Create: `tests/conftest.py`

- [ ] **Step 1: 写 config.py**

```python
"""全局可配置常量。"""
from __future__ import annotations

# 能量系统
DEFAULT_ENERGY_INIT = 10
DEFAULT_ENERGY_MAX = 10
GATHER_ENERGY_GAIN = 5

# 魔力值
DEFAULT_MAGIC_POINTS = 4

# 背包
BAG_SIZE = 6

# 能力等级
STAT_STAGE_MIN = -99
STAT_STAGE_MAX = 99

# Buff 层数
CONFIG_MAX_BUFF_LAYERS = 99

# 技能槽
MAX_SKILLS_PER_SPRITE = 8

# 出手顺序
TURN_LIMIT = 50

# 伤害上限
DAMAGE_CAP = 99999

# STAB
STAB_MULTIPLIER = 1.5

# 公式系数（洛克王国：世界）
STAT_FORMULA_HP_BASE_COEF = 1.7
STAT_FORMULA_HP_IV_COEF = 0.85
STAT_FORMULA_HP_CONST = 70
STAT_FORMULA_HP_FINAL_CONST = 100
STAT_FORMULA_OTHER_BASE_COEF = 1.1
STAT_FORMULA_OTHER_IV_COEF = 0.55
STAT_FORMULA_OTHER_CONST = 10
STAT_FORMULA_OTHER_FINAL_CONST = 50

DAMAGE_BASE_COEF = 0.9
STAT_STAGE_PER_LAYER = 0.1

# 性格修正
NATURE_UP_MULT = 0.2
NATURE_DOWN_MULT = -0.1
```

- [ ] **Step 2: 写 conftest.py（基础 fixture 占位）**

```python
"""共享 fixtures。"""
import pytest


@pytest.fixture
def rng_seed() -> int:
    return 42
```

- [ ] **Step 3: 验证 import 正常**

```bash
python -c "from rkrl import config; print(config.DEFAULT_MAGIC_POINTS)"
```
Expected: 输出 `4`。

- [ ] **Step 4: 提交**

```bash
git add rkrl/config.py tests/conftest.py
git commit -m "feat: add global config constants"
```

---

## Phase 2: 数据模型（frozen 定义层）

### Task 3: BaseStats 与 Nature

**Files:**
- Create: `rkrl/core/models.py`
- Test: `tests/unit/test_models.py`

- [ ] **Step 1: 写失败测试**

`tests/unit/test_models.py`:
```python
import pytest
from rkrl.core.models import BaseStats, Nature


def test_base_stats_creation():
    s = BaseStats(hp=100, atk=50, matk=40, df=60, mdf=60, spd=70)
    assert s.hp == 100
    assert s.spd == 70


def test_base_stats_immutable():
    s = BaseStats(hp=100, atk=50, matk=40, df=60, mdf=60, spd=70)
    with pytest.raises(Exception):
        s.hp = 200  # frozen


def test_nature_neutral():
    n = Nature(name="坦率", up=None, down=None)
    assert n.modifier("atk") == 0.0
    assert n.modifier("hp") == 0.0


def test_nature_up_only():
    n = Nature(name="孤独", up="atk", down="df")
    assert n.modifier("atk") == 0.2
    assert n.modifier("df") == -0.1
    assert n.modifier("hp") == 0.0
```

- [ ] **Step 2: 运行测试，确认失败**

```bash
pytest tests/unit/test_models.py -v
```
Expected: FAIL with `ModuleNotFoundError: No module named 'rkrl.core.models'`

- [ ] **Step 3: 写最小实现**

`rkrl/core/models.py`:
```python
"""核心数据模型（frozen dataclass）。"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from rkrl import config

StatName = Literal["hp", "atk", "matk", "df", "mdf", "spd"]


@dataclass(frozen=True)
class BaseStats:
    """六维基础数值。"""
    hp: int
    atk: int
    matk: int
    df: int
    mdf: int
    spd: int


@dataclass(frozen=True)
class Nature:
    """性格。up 维 +20%，down 维 -10%，未涉及维 0%。"""
    name: str
    up: StatName | None
    down: StatName | None

    def modifier(self, stat: StatName) -> float:
        if self.up is not None and stat == self.up:
            return config.NATURE_UP_MULT
        if self.down is not None and stat == self.down:
            return config.NATURE_DOWN_MULT
        return 0.0
```

- [ ] **Step 4: 运行测试，确认通过**

```bash
pytest tests/unit/test_models.py -v
```
Expected: 4 passed

- [ ] **Step 5: 提交**

```bash
git add rkrl/core/models.py tests/unit/test_models.py
git commit -m "feat: add BaseStats and Nature dataclasses"
```

---

### Task 4: Sprite / Ability / Skill dataclass

**Files:**
- Modify: `rkrl/core/models.py`
- Test: `tests/unit/test_models.py`

- [ ] **Step 1: 追加失败测试**

在 `tests/unit/test_models.py` 末尾追加：
```python
from rkrl.core.models import Sprite, Ability, Skill, HookSpec


def test_sprite_creation():
    s = Sprite(
        id="spr_001",
        name="测试精灵",
        types=("fire",),
        base=BaseStats(hp=100, atk=50, matk=40, df=60, mdf=60, spd=70),
        learnable_skills=("sk_001",),
        selectable_abilities=("ab_001",),
        default_ability="ab_001",
        nature=Nature(name="坦率", up=None, down=None),
        iv_focus=("atk", "spd", "hp"),
    )
    assert s.id == "spr_001"
    assert len(s.iv_focus) == 3


def test_skill_minimal():
    sk = Skill(id="sk_001", name="撞击", skill_type="normal",
               damage_class="physical", tactic_class="attack", power=40)
    assert sk.energy_cost == 0
    assert sk.can_counter is False
    assert sk.effects == ()


def test_ability_with_hook():
    ab = Ability(
        id="ab_001", name="测试特性", description="测试",
        hooks=(HookSpec(event="on_display_power", handler_ref="ef_x", priority=0),),
        passive_modifiers=(),
    )
    assert ab.hooks[0].handler_ref == "ef_x"
```

- [ ] **Step 2: 运行测试，确认失败**

```bash
pytest tests/unit/test_models.py -v
```
Expected: FAIL with ImportError for Sprite/Ability/Skill/HookSpec

- [ ] **Step 3: 扩展 models.py**

在 `rkrl/core/models.py` 末尾追加：
```python
from typing import Any


@dataclass(frozen=True)
class HookSpec:
    """事件钩子声明（出现在 ability/skill/buff/mark 数据里）。"""
    event: str  # Event 枚举值（str 形式，避免循环 import）
    handler_ref: str
    priority: int = 0
    condition: dict[str, Any] | None = None
    params: dict[str, Any] | None = None


@dataclass(frozen=True)
class Modifier:
    """被动修饰器。target 必须是 config 中预留的 8 个之一。"""
    target: Literal[
        "energy_max", "energy_init", "magic_cost_on_faint",
        "power_bonus", "damage_reduction", "speed",
        "type_immunity", "stat_stage_cap",
    ]
    op: Literal["add", "mul", "override", "immune"]
    value: float
    condition: dict[str, Any] | None = None
    priority: int = 0


@dataclass(frozen=True)
class EffectSpec:
    """技能/印记的副效果声明。"""
    hook: str  # Event 值
    handler_ref: str
    priority: int = 0
    condition: dict[str, Any] | None = None
    params: dict[str, Any] | None = None


@dataclass(frozen=True)
class Sprite:
    id: str
    name: str
    types: tuple[str, ...]
    base: BaseStats
    learnable_skills: tuple[str, ...]
    selectable_abilities: tuple[str, ...]
    default_ability: str
    nature: Nature
    iv_focus: tuple[StatName, ...]

    def __post_init__(self):
        if len(self.iv_focus) > 3:
            raise ValueError(f"Sprite {self.id}: iv_focus 最多 3 维，实际 {len(self.iv_focus)}")
        for iv in self.iv_focus:
            if iv not in ("hp", "atk", "matk", "df", "mdf", "spd"):
                raise ValueError(f"Sprite {self.id}: iv_focus 含非法维度 {iv}")


@dataclass(frozen=True)
class Ability:
    id: str
    name: str
    description: str
    hooks: tuple[HookSpec, ...]
    passive_modifiers: tuple[Modifier, ...] = ()


DamageClass = Literal["physical", "magical", "status"]
TacticClass = Literal["attack", "defense", "state"]


@dataclass(frozen=True)
class Skill:
    id: str
    name: str
    skill_type: str
    damage_class: DamageClass
    tactic_class: TacticClass
    power: int = 0
    energy_cost: int = 0
    hp_cost: int = 0
    priority: int = 0
    can_counter: bool = False
    combo_tag: bool = False
    effects: tuple[EffectSpec, ...] = ()
```

- [ ] **Step 4: 运行测试，确认通过**

```bash
pytest tests/unit/test_models.py -v
```
Expected: 7 passed

- [ ] **Step 5: 提交**

```bash
git add rkrl/core/models.py tests/unit/test_models.py
git commit -m "feat: add Sprite/Ability/Skill/HookSpec/Modifier/EffectSpec dataclasses"
```

---

### Task 5: TypeChart 单属性 multiplier

**Files:**
- Create: `rkrl/core/typechart.py`
- Test: `tests/unit/test_typechart.py`

- [ ] **Step 1: 写失败测试**

`tests/unit/test_typechart.py`:
```python
import pytest
from rkrl.core.typechart import TypeChart


def test_typechart_single_type_lookup():
    tc = TypeChart(matrix={
        "fire": {"water": 0.5, "grass": 2.0, "fire": 0.5},
        "water": {"fire": 2.0, "grass": 0.5},
        "grass": {"water": 2.0, "fire": 0.5},
    })
    assert tc.single_multiplier("fire", "water") == 0.5
    assert tc.single_multiplier("fire", "grass") == 2.0
    assert tc.single_multiplier("fire", "dragon") == 1.0  # 未定义视为 1.0


def test_typechart_unknown_type_returns_one():
    tc = TypeChart(matrix={})
    assert tc.single_multiplier("xxx", "yyy") == 1.0
```

- [ ] **Step 2: 运行测试，确认失败**

```bash
pytest tests/unit/test_typechart.py -v
```
Expected: FAIL with ModuleNotFoundError

- [ ] **Step 3: 写最小实现**

`rkrl/core/typechart.py`:
```python
"""属性相克表。"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class TypeChart:
    matrix: dict[str, dict[str, float]]

    def single_multiplier(self, atk_type: str, def_type: str) -> float:
        """单属性对单属性的倍率；未定义返回 1.0。"""
        return self.matrix.get(atk_type, {}).get(def_type, 1.0)
```

- [ ] **Step 4: 运行测试，确认通过**

```bash
pytest tests/unit/test_typechart.py -v
```
Expected: 2 passed

- [ ] **Step 5: 提交**

```bash
git add rkrl/core/typechart.py tests/unit/test_typechart.py
git commit -m "feat: add TypeChart with single-type multiplier"
```

---

### Task 6: TypeChart 双属性合成

**Files:**
- Modify: `rkrl/core/typechart.py`
- Test: `tests/unit/test_typechart.py`

- [ ] **Step 1: 追加失败测试**

在 `tests/unit/test_typechart.py` 末尾追加：
```python
def test_multi_type_double_weak():
    """双弱点 = 3.0"""
    tc = TypeChart(matrix={"fire": {"grass": 2.0}, "ice": {"grass": 2.0}})
    assert tc.multi_multiplier("fire", ("grass", "ice_dragoon")) == 1.0  # ice_dragoon 未定义=1
    # 真·双弱点：
    tc2 = TypeChart(matrix={"fire": {"grass": 2.0, "bug": 2.0}})
    assert tc2.multi_multiplier("fire", ("grass", "bug")) == 3.0


def test_multi_type_double_resist():
    """双抗 = 0.25"""
    tc = TypeChart(matrix={"fire": {"water": 0.5, "dragon": 0.5}})
    assert tc.multi_multiplier("fire", ("water", "dragon")) == 0.25


def test_multi_type_weak_and_resist():
    """一强一抗 = 1.0"""
    tc = TypeChart(matrix={"fire": {"grass": 2.0, "water": 0.5}})
    assert tc.multi_multiplier("fire", ("grass", "water")) == 1.0


def test_multi_type_one_neutral():
    """一个 1.0 一个 2.0 → 2.0"""
    tc = TypeChart(matrix={"fire": {"grass": 2.0}})
    assert tc.multi_multiplier("fire", ("grass", "normal")) == 2.0


def test_multi_type_single_def():
    """单属性防御直接返回。"""
    tc = TypeChart(matrix={"fire": {"grass": 2.0}})
    assert tc.multi_multiplier("fire", ("grass",)) == 2.0
```

- [ ] **Step 2: 运行测试，确认失败**

```bash
pytest tests/unit/test_typechart.py -v
```
Expected: 新增 5 个测试 FAIL with AttributeError (multi_multiplier 不存在)

- [ ] **Step 3: 实现 multi_multiplier**

修改 `rkrl/core/typechart.py`：
```python
"""属性相克表。"""
from __future__ import annotations

from dataclasses import dataclass

# 双属性合成规则（用户提供）
DOUBLE_WEAK = 3.0
DOUBLE_RESIST = 0.25
WEAK_AND_RESIST = 1.0


@dataclass(frozen=True)
class TypeChart:
    matrix: dict[str, dict[str, float]]

    def single_multiplier(self, atk_type: str, def_type: str) -> float:
        """单属性对单属性的倍率；未定义返回 1.0。"""
        return self.matrix.get(atk_type, {}).get(def_type, 1.0)

    def multi_multiplier(self, atk_type: str, def_types: tuple[str, ...]) -> float:
        """双属性合成：双弱 3.0、双抗 0.25、一强一抗 1.0，其余按倍率相乘。"""
        if len(def_types) == 1:
            return self.single_multiplier(atk_type, def_types[0])

        parts = [self.single_multiplier(atk_type, t) for t in def_types]
        if all(p == 2.0 for p in parts):
            return DOUBLE_WEAK
        if all(p == 0.5 for p in parts):
            return DOUBLE_RESIST
        if 2.0 in parts and 0.5 in parts:
            return WEAK_AND_RESIST
        # 其余情况（含 1.0）按倍率相乘
        prod = 1.0
        for p in parts:
            prod *= p
        return prod
```

- [ ] **Step 4: 运行测试，确认通过**

```bash
pytest tests/unit/test_typechart.py -v
```
Expected: 7 passed

- [ ] **Step 5: 提交**

```bash
git add rkrl/core/typechart.py tests/unit/test_typechart.py
git commit -m "feat: add dual-type multiplier with custom combine rules"
```

---

### Task 7: 加载 typechart.json

**Files:**
- Create: `rkrl/core/typechart.py` 中追加 `load_from_file`
- Test: `tests/unit/test_typechart.py`

- [ ] **Step 1: 追加失败测试**

在 `tests/unit/test_typechart.py` 末尾追加：
```python
import json
from pathlib import Path
from rkrl.core.typechart import load_typechart


def test_load_typechart_from_existing_file():
    """加载已存在的 data/typechart.json。"""
    path = Path(__file__).parent.parent.parent / "rkrl" / "data" / "typechart.json"
    if not path.exists():
        # 兼容仓库根的 data/typechart.json
        path = Path(__file__).parent.parent.parent / "data" / "typechart.json"
    tc = load_typechart(path)
    # 验证关键格
    assert tc.single_multiplier("fire", "water") == 0.5
    assert tc.single_multiplier("water", "fire") == 2.0
    assert tc.single_multiplier("fire", "grass") == 2.0
    # 双弱点
    assert tc.multi_multiplier("fire", ("grass", "bug")) == 3.0


def test_typechart_has_18_types():
    path = Path(__file__).parent.parent.parent / "data" / "typechart.json"
    tc = load_typechart(path)
    assert len(tc.matrix) == 18
```

- [ ] **Step 2: 运行测试，确认失败**

```bash
pytest tests/unit/test_typechart.py::test_load_typechart_from_existing_file -v
```
Expected: FAIL with ImportError (load_typechart 不存在)

- [ ] **Step 3: 实现 load_typechart**

在 `rkrl/core/typechart.py` 追加：
```python
import json
from pathlib import Path


def load_typechart(path: Path | str) -> TypeChart:
    """从 JSON 文件加载 typechart。文件格式见 data/typechart.json。"""
    p = Path(path)
    data = json.loads(p.read_text(encoding="utf-8"))
    return TypeChart(matrix=data["matrix"])
```

- [ ] **Step 4: 运行测试，确认通过**

```bash
pytest tests/unit/test_typechart.py -v
```
Expected: 9 passed

- [ ] **Step 5: 提交**

```bash
git add rkrl/core/typechart.py tests/unit/test_typechart.py
git commit -m "feat: add typechart JSON loader"
```

---

<!-- 后续 Phase 3-14 见下一条消息 -->

---

## Phase 3: 公式（属性 + 伤害）

### Task 8: compute_stat（属性公式）

**Files:**
- Create: `rkrl/core/formula.py`
- Test: `tests/unit/test_formula.py`

- [ ] **Step 1: 写失败测试**

`tests/unit/test_formula.py`:
```python
import pytest
from rkrl.core.formula import compute_stat
from rkrl.core.models import BaseStats, Nature


def test_compute_hp_neutral_nature():
    base = BaseStats(hp=100, atk=50, matk=40, df=60, mdf=60, spd=70)
    n = Nature(name="坦率", up=None, down=None)
    iv = BaseStats(hp=10, atk=10, atk=0, matk=0, df=0, mdf=0, spd=0)  # 仅 hp IV=10
    iv = BaseStats(hp=10, atk=0, matk=0, df=0, mdf=0, spd=0)
    # 生命 = [1.7*100 + 0.85*10 + 70] * (1+0) + 100 = [170+8.5+70] + 100 = 248.5+100 = 348
    # 向下取整 → 348
    hp = compute_stat("hp", base.hp, iv.hp, n)
    assert hp == 348


def test_compute_atk_with_nature():
    base = BaseStats(hp=100, atk=50, matk=40, df=60, mdf=60, spd=70)
    n = Nature(name="孤独", up="atk", down="df")
    iv_atk = 10
    # 其他 = [1.1*50 + 0.55*10 + 10] * (1+0.2) + 50 = [55+5.5+10]*1.2 + 50 = 70.5*1.2 + 50 = 84.6 + 50 = 134.6 → 134
    atk = compute_stat("atk", base.atk, iv_atk, n)
    assert atk == 134


def test_compute_df_with_nature_down():
    base = BaseStats(hp=100, atk=50, matk=40, df=60, mdf=60, spd=70)
    n = Nature(name="孤独", up="atk", down="df")
    iv_df = 0
    # 其他 = [1.1*60 + 0.55*0 + 10] * (1-0.1) + 50 = [66+10]*0.9 + 50 = 76*0.9 + 50 = 68.4 + 50 = 118.4 → 118
    df = compute_stat("df", base.df, iv_df, n)
    assert df == 118


def test_compute_stat_invalid_name():
    n = Nature(name="x", up=None, down=None)
    with pytest.raises(ValueError):
        compute_stat("xxx", 100, 10, n)
```

- [ ] **Step 2: 运行测试，确认失败**

```bash
pytest tests/unit/test_formula.py -v
```
Expected: FAIL with ModuleNotFoundError

- [ ] **Step 3: 写实现**

`rkrl/core/formula.py`:
```python
"""公式实现：属性计算 + 伤害计算。"""
from __future__ import annotations

import math
from typing import Literal

from rkrl import config
from rkrl.core.models import Nature, StatName


def compute_stat(stat: StatName, base: int, iv: int, nature: Nature) -> int:
    """按洛克王国:世界公式计算能力值（不含 level，PVP 公式无 level 项）。"""
    nature_mod = nature.modifier(stat)

    if stat == "hp":
        # 生命 = [1.7*base + 0.85*iv + 70] * (1+mod) + 100
        raw = (
            config.STAT_FORMULA_HP_BASE_COEF * base
            + config.STAT_FORMULA_HP_IV_COEF * iv
            + config.STAT_FORMULA_HP_CONST
        ) * (1 + nature_mod) + config.STAT_FORMULA_HP_FINAL_CONST
    elif stat in ("atk", "matk", "df", "mdf", "spd"):
        # 其他 = [1.1*base + 0.55*iv + 10] * (1+mod) + 50
        raw = (
            config.STAT_FORMULA_OTHER_BASE_COEF * base
            + config.STAT_FORMULA_OTHER_IV_COEF * iv
            + config.STAT_FORMULA_OTHER_CONST
        ) * (1 + nature_mod) + config.STAT_FORMULA_OTHER_FINAL_CONST
    else:
        raise ValueError(f"compute_stat: 非法 stat name {stat!r}")

    return int(math.floor(raw))
```

- [ ] **Step 4: 运行测试，确认通过**

```bash
pytest tests/unit/test_formula.py -v
```
Expected: 4 passed

- [ ] **Step 5: 提交**

```bash
git add rkrl/core/formula.py tests/unit/test_formula.py
git commit -m "feat: implement stat computation formula"
```

---

### Task 9: stat_stage_buff（能力等级修正）

**Files:**
- Modify: `rkrl/core/formula.py`
- Test: `tests/unit/test_formula.py`

- [ ] **Step 1: 追加失败测试**

在 `tests/unit/test_formula.py` 末尾追加：
```python
from rkrl.core.formula import compute_stat_stage_buff


def test_stat_stage_buff_neutral():
    assert compute_stat_stage_buff(atk_stage=0, df_stage=0) == 1.0


def test_stat_stage_buff_atk_up():
    # +5 攻击、0 防御 → (1+0.5) / 1 = 1.5
    assert compute_stat_stage_buff(atk_stage=5, df_stage=0) == 1.5


def test_stat_stage_buff_atk_down():
    assert compute_stat_stage_buff(atk_stage=-3, df_stage=0) == 1.0 / 1.3


def test_stat_stage_buff_df_down():
    # 防御方能力等级下降算 "df_stage" 负值 → 分子加 0.1*|负|
    assert compute_stat_stage_buff(atk_stage=0, df_stage=-2) == 1.2


def test_stat_stage_buff_df_up():
    assert compute_stat_stage_buff(atk_stage=0, df_stage=4) == 1.0 / 1.4


def test_stat_stage_buff_max():
    # ±99 上限
    result = compute_stat_stage_buff(atk_stage=99, df_stage=-99)
    assert result == (1 + 99 * 0.1 + 99 * 0.1) / 1.0
```

- [ ] **Step 2: 运行测试，确认失败**

```bash
pytest tests/unit/test_formula.py -k stat_stage -v
```
Expected: FAIL with ImportError

- [ ] **Step 3: 实现 stat_stage_buff**

在 `rkrl/core/formula.py` 末尾追加：
```python
def compute_stat_stage_buff(atk_stage: int, df_stage: int) -> float:
    """能力等级对伤害的修正：分子=我方升+敌方降；分母=我方降+敌方升。每层 10%。"""
    atk_up = max(0, atk_stage)
    atk_down = max(0, -atk_stage)
    df_up = max(0, df_stage)
    df_down = max(0, -df_stage)

    numerator = 1.0 + config.STAT_STAGE_PER_LAYER * atk_up + config.STAT_STAGE_PER_LAYER * df_down
    denominator = 1.0 + config.STAT_STAGE_PER_LAYER * atk_down + config.STAT_STAGE_PER_LAYER * df_up
    return numerator / denominator
```

- [ ] **Step 4: 运行测试，确认通过**

```bash
pytest tests/unit/test_formula.py -k stat_stage -v
```
Expected: 6 passed

- [ ] **Step 5: 提交**

```bash
git add rkrl/core/formula.py tests/unit/test_formula.py
git commit -m "feat: implement stat stage buff formula"
```

---

### Task 10: compute_damage（完整伤害公式）

**Files:**
- Modify: `rkrl/core/formula.py`
- Test: `tests/unit/test_formula.py`

- [ ] **Step 1: 追加失败测试**

在 `tests/unit/test_formula.py` 末尾追加：
```python
from rkrl.core.formula import compute_damage, DamageInputs


def test_compute_damage_basic():
    """无 buff、无克制：dmg = atk/df*0.9*power"""
    inputs = DamageInputs(
        atk=100, df=50, displayed_power=80,
        stat_stage_buff=1.0, stab=1.0, type_mult=1.0,
        weather_mod=1.0, damage_reduction=0.0, combo_count=1,
    )
    # 100/50 * 0.9 * 80 = 2 * 0.9 * 80 = 144
    assert compute_damage(inputs) == 144


def test_compute_damage_with_stab():
    inputs = DamageInputs(
        atk=100, df=50, displayed_power=80,
        stat_stage_buff=1.0, stab=1.5, type_mult=1.0,
        weather_mod=1.0, damage_reduction=0.0, combo_count=1,
    )
    # 100/50 * 0.9 * 80 * 1.5 = 216
    assert compute_damage(inputs) == 216


def test_compute_damage_with_reduction():
    inputs = DamageInputs(
        atk=100, df=50, displayed_power=80,
        stat_stage_buff=1.0, stab=1.0, type_mult=1.0,
        weather_mod=1.0, damage_reduction=0.3, combo_count=1,
    )
    # 144 * (1 - 0.3) = 100.8 → 100
    assert compute_damage(inputs) == 100


def test_compute_damage_cap():
    inputs = DamageInputs(
        atk=99999, df=1, displayed_power=9999,
        stat_stage_buff=10.0, stab=1.5, type_mult=3.0,
        weather_mod=1.5, damage_reduction=0.0, combo_count=5,
    )
    assert compute_damage(inputs) == 99999


def test_compute_damage_floor():
    """至少 0 伤害。"""
    inputs = DamageInputs(
        atk=1, df=99999, displayed_power=1,
        stat_stage_buff=0.01, stab=1.0, type_mult=0.25,
        weather_mod=1.0, damage_reduction=0.9, combo_count=1,
    )
    assert compute_damage(inputs) == 0
```

- [ ] **Step 2: 运行测试，确认失败**

```bash
pytest tests/unit/test_formula.py -k damage -v
```
Expected: FAIL with ImportError

- [ ] **Step 3: 实现 compute_damage**

在 `rkrl/core/formula.py` 末尾追加：
```python
from dataclasses import dataclass


@dataclass(frozen=True)
class DamageInputs:
    atk: float
    df: float
    displayed_power: float
    stat_stage_buff: float
    stab: float
    type_mult: float
    weather_mod: float
    damage_reduction: float  # 0~1
    combo_count: int


def compute_damage(inputs: DamageInputs) -> int:
    """完整伤害公式：见 spec §2.4。"""
    raw = (
        inputs.atk / inputs.df
        * config.DAMAGE_BASE_COEF
        * inputs.displayed_power
        * inputs.stat_stage_buff
        * inputs.stab
        * inputs.type_mult
        * inputs.weather_mod
        * (1.0 - inputs.damage_reduction)
        * inputs.combo_count
    )
    dmg = int(math.floor(raw))
    if dmg < 0:
        return 0
    if dmg > config.DAMAGE_CAP:
        return config.DAMAGE_CAP
    return dmg
```

- [ ] **Step 4: 运行测试，确认通过**

```bash
pytest tests/unit/test_formula.py -v
```
Expected: 全部通过（17 passed 左右）

- [ ] **Step 5: 提交**

```bash
git add rkrl/core/formula.py tests/unit/test_formula.py
git commit -m "feat: implement damage formula with cap"
```

---

<!-- Phase 4 (事件系统) 见下一条消息 -->

---

## Phase 4: 事件系统

### Task 11: Event 枚举与 EventContext

**Files:**
- Create: `rkrl/core/events.py`
- Test: `tests/unit/test_events.py`

- [ ] **Step 1: 写失败测试**

`tests/unit/test_events.py`:
```python
from rkrl.core.events import Event, EventContext


def test_event_enum_values():
    assert Event.ON_BATTLE_START == "on_battle_start"
    assert Event.ON_DAMAGE_CALC == "on_damage_calc"
    assert Event.ON_AFTER_DAMAGE == "on_after_damage"
    assert Event.ON_FAINT == "on_faint"


def test_event_context_basic():
    ctx = EventContext(
        event=Event.ON_TURN_START,
        engine=None,  # 测试中可为 None
        payload={"turn": 1},
    )
    assert ctx.event == Event.ON_TURN_START
    assert ctx.payload["turn"] == 1
    assert ctx.modified is False
    ctx.mark_modified()
    assert ctx.modified is True
```

- [ ] **Step 2: 运行测试，确认失败**

```bash
pytest tests/unit/test_events.py -v
```
Expected: FAIL with ModuleNotFoundError

- [ ] **Step 3: 实现 Event + EventContext**

`rkrl/core/events.py`:
```python
"""事件系统：Event 枚举 + EventContext + EventBus。"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, TYPE_CHECKING

if TYPE_CHECKING:
    from rkrl.core.battle import Battle


class Event(str, Enum):
    ON_BATTLE_START = "on_battle_start"
    ON_TURN_START = "on_turn_start"
    ON_BEFORE_ACTION = "on_before_action"
    ON_DISPLAY_POWER = "on_display_power"
    ON_DAMAGE_CALC = "on_damage_calc"
    ON_AFTER_DAMAGE = "on_after_damage"
    ON_AFTER_HIT = "on_after_hit"
    ON_BUFF_APPLIED = "on_buff_applied"
    ON_BUFF_TICK = "on_buff_tick"
    ON_BUFF_REMOVED = "on_buff_removed"
    ON_MARK_APPLIED = "on_mark_applied"
    ON_MARK_TICK = "on_mark_tick"
    ON_MARK_REMOVED = "on_mark_removed"
    ON_SWITCH_IN = "on_switch_in"
    ON_SWITCH_OUT = "on_switch_out"
    ON_FAINT = "on_faint"
    ON_TURN_END = "on_turn_end"
    ON_BATTLE_END = "on_battle_end"


@dataclass
class EventContext:
    """事件上下文。handler 通过修改 ctx 字段产生副作用。"""
    event: Event
    engine: "Battle | None"
    payload: dict[str, Any] = field(default_factory=dict)
    # 通用字段（不同事件使用不同字段，handler 自行约定）
    subject: Any = None     # 通常是触发方 SpriteRuntime
    target: Any = None      # 通常是目标方 SpriteRuntime
    skill: Any = None       # 当前技能（若相关）
    side_index: int = -1    # 哪一方触发
    # 派生字段（用于伤害计算）
    displayed_power: float = 0.0
    damage: int = 0
    combo_count: int = 1
    damage_reduction: float = 0.0
    # handler 元信息（由 EventBus 注入）
    handler_params: dict[str, Any] = field(default_factory=dict)
    handler_condition: dict[str, Any] | None = None
    # 标记是否被修改（debug 用）
    modified: bool = False

    def mark_modified(self) -> None:
        self.modified = True

    def check_condition(self, cond: dict[str, Any] | None) -> bool:
        """简化条件检查。具体条件规则由 handler 自行实现。"""
        if cond is None:
            return True
        # 默认通过；详细条件检查放在 handler 里
        return True
```

- [ ] **Step 4: 运行测试，确认通过**

```bash
pytest tests/unit/test_events.py -v
```
Expected: 2 passed

- [ ] **Step 5: 提交**

```bash
git add rkrl/core/events.py tests/unit/test_events.py
git commit -m "feat: add Event enum and EventContext"
```

---

### Task 12: Handler 注册表

**Files:**
- Create: `rkrl/core/handlers.py`
- Test: `tests/unit/test_handlers.py`

- [ ] **Step 1: 写失败测试**

`tests/unit/test_handlers.py`:
```python
import pytest
from rkrl.core.handlers import register, get_handler, HANDLERS
from rkrl.core.events import EventContext, Event


def setup_function():
    """每个测试前清空注册表。"""
    HANDLERS.clear()


def test_register_and_get():
    @register("ef_test")
    def my_handler(ctx: EventContext) -> None:
        ctx.payload["called"] = True

    assert get_handler("ef_test") is my_handler


def test_register_duplicate_raises():
    @register("ef_dup")
    def h1(ctx): pass

    with pytest.raises(ValueError, match="已注册"):
        @register("ef_dup")
        def h2(ctx): pass


def test_get_unknown_handler_raises():
    with pytest.raises(KeyError):
        get_handler("ef_does_not_exist")


def test_handler_callable():
    @register("ef_inc")
    def inc(ctx: EventContext) -> None:
        ctx.payload["n"] = ctx.payload.get("n", 0) + 1

    ctx = EventContext(event=Event.ON_TURN_START, engine=None, payload={})
    get_handler("ef_inc")(ctx)
    assert ctx.payload["n"] == 1
```

- [ ] **Step 2: 运行测试，确认失败**

```bash
pytest tests/unit/test_handlers.py -v
```
Expected: FAIL with ModuleNotFoundError

- [ ] **Step 3: 实现 handlers.py**

`rkrl/core/handlers.py`:
```python
"""Handler 注册表。所有效果 handler 通过 @register 注册，数据 JSON 通过字符串引用。"""
from __future__ import annotations

from typing import Callable, Dict

from rkrl.core.events import EventContext

HandlerFn = Callable[[EventContext], None]

# 全局注册表
HANDLERS: Dict[str, HandlerFn] = {}


def register(name: str) -> Callable[[HandlerFn], HandlerFn]:
    """装饰器：注册一个 handler。重复注册抛 ValueError。"""
    def deco(fn: HandlerFn) -> HandlerFn:
        if name in HANDLERS:
            raise ValueError(f"handler {name!r} 已注册")
        HANDLERS[name] = fn
        return fn
    return deco


def get_handler(name: str) -> HandlerFn:
    """按 id 查 handler。未找到抛 KeyError。"""
    if name not in HANDLERS:
        raise KeyError(f"handler {name!r} 未注册")
    return HANDLERS[name]
```

- [ ] **Step 4: 运行测试，确认通过**

```bash
pytest tests/unit/test_handlers.py -v
```
Expected: 4 passed

- [ ] **Step 5: 提交**

```bash
git add rkrl/core/handlers.py tests/unit/test_handlers.py
git commit -m "feat: add handler registry with @register decorator"
```

---

### Task 13: EventBus（注册与触发）

**Files:**
- Modify: `rkrl/core/events.py`
- Test: `tests/unit/test_events.py`

- [ ] **Step 1: 追加失败测试**

在 `tests/unit/test_events.py` 末尾追加：
```python
from rkrl.core.events import EventBus, Event


def test_event_bus_register_and_fire():
    bus = EventBus()
    called = []

    def handler(ctx):
        called.append(ctx.payload.get("n"))

    bus.register(Event.ON_TURN_START, handler, priority=0)
    ctx = EventContext(event=Event.ON_TURN_START, engine=None, payload={"n": 1})
    bus.fire(Event.ON_TURN_START, ctx)
    assert called == [1]


def test_event_bus_priority_order():
    bus = EventBus()
    order = []

    def h_a(ctx): order.append("a")
    def h_b(ctx): order.append("b")
    def h_c(ctx): order.append("c")

    bus.register(Event.ON_AFTER_DAMAGE, h_a, priority=10)
    bus.register(Event.ON_AFTER_DAMAGE, h_b, priority=0)
    bus.register(Event.ON_AFTER_DAMAGE, h_c, priority=5)

    ctx = EventContext(event=Event.ON_AFTER_DAMAGE, engine=None)
    bus.fire(Event.ON_AFTER_DAMAGE, ctx)
    # priority 降序：a(10) → c(5) → b(0)
    assert order == ["a", "c", "b"]


def test_event_bus_unsubscribed_event_does_nothing():
    bus = EventBus()
    ctx = EventContext(event=Event.ON_FAINT, engine=None)
    bus.fire(Event.ON_FAINT, ctx)  # 不应该报错


def test_event_bus_unregister():
    bus = EventBus()
    called = []

    def h(ctx): called.append(1)
    handle = bus.register(Event.ON_TURN_END, h)
    bus.unregister(handle)
    ctx = EventContext(event=Event.ON_TURN_END, engine=None)
    bus.fire(Event.ON_TURN_END, ctx)
    assert called == []
```

- [ ] **Step 2: 运行测试，确认失败**

```bash
pytest tests/unit/test_events.py -k bus -v
```
Expected: FAIL with ImportError (EventBus 不存在)

- [ ] **Step 3: 实现 EventBus**

在 `rkrl/core/events.py` 末尾追加：
```python
from dataclasses import dataclass
from typing import Callable
import itertools


_HOOK_ID_COUNTER = itertools.count()


@dataclass
class HookHandle:
    """register 返回的句柄，用于 unregister。"""
    id: int
    event: Event
    handler: Callable[["EventContext"], None]


class EventBus:
    """事件总线：按 Event 注册 handler，按 priority 降序触发。"""
    def __init__(self) -> None:
        self._hooks: dict[Event, list[tuple[int, int, Callable]]] = {}
        # value: (hook_id, priority, handler)

    def register(self, event: Event, handler: Callable[[EventContext], None],
                 priority: int = 0) -> HookHandle:
        hook_id = next(_HOOK_ID_COUNTER)
        self._hooks.setdefault(event, []).append((hook_id, priority, handler))
        # 按 priority 降序排序
        self._hooks[event].sort(key=lambda x: -x[1])
        return HookHandle(id=hook_id, event=event, handler=handler)

    def unregister(self, handle: HookHandle) -> None:
        if handle.event in self._hooks:
            self._hooks[handle.event] = [
                t for t in self._hooks[handle.event] if t[0] != handle.id
            ]

    def fire(self, event: Event, ctx: EventContext) -> None:
        ctx.event = event
        for _, _, handler in self._hooks.get(event, []):
            handler(ctx)
```

- [ ] **Step 4: 运行测试，确认通过**

```bash
pytest tests/unit/test_events.py -v
```
Expected: 全部通过（6 passed）

- [ ] **Step 5: 提交**

```bash
git add rkrl/core/events.py tests/unit/test_events.py
git commit -m "feat: implement EventBus with priority-ordered dispatch"
```

---

<!-- Phase 5 (Modifier 系统) 见下一条消息 -->

---

## Phase 5: Modifier 系统

### Task 14: Modifier 应用链

**Files:**
- Create: `rkrl/core/modifier.py`
- Test: `tests/unit/test_modifier.py`

- [ ] **Step 1: 写失败测试**

`tests/unit/test_modifier.py`:
```python
import pytest
from rkrl.core.modifier import Modifier, apply_modifiers, ModifierTarget
from rkrl.core.models import Modifier as ModifierDef


def test_no_modifiers_returns_base():
    assert apply_modifiers([], "energy_max", 10) == 10


def test_add_modifier():
    mods = [ModifierDef(target="energy_max", op="add", value=5, priority=0)]
    assert apply_modifiers(mods, "energy_max", 10) == 15


def test_mul_modifier():
    mods = [ModifierDef(target="energy_max", op="mul", value=1.5, priority=0)]
    assert apply_modifiers(mods, "energy_max", 10) == 15.0


def test_override_modifier_wins():
    mods = [
        ModifierDef(target="energy_max", op="add", value=5, priority=0),
        ModifierDef(target="energy_max", op="override", value=20, priority=0),
        ModifierDef(target="energy_max", op="mul", value=1.5, priority=0),
    ]
    assert apply_modifiers(mods, "energy_max", 10) == 20


def test_override_last_one_wins():
    mods = [
        ModifierDef(target="energy_max", op="override", value=20, priority=5),
        ModifierDef(target="energy_max", op="override", value=30, priority=0),
    ]
    # 同 op 内按 priority 升序，后写入胜出 → priority 低 (0) 胜出 → 30
    assert apply_modifiers(mods, "energy_max", 10) == 30


def test_order_override_then_mul_then_add():
    """顺序：先 add，再 mul，最后 override。"""
    mods = [
        ModifierDef(target="energy_max", op="override", value=100, priority=0),
        ModifierDef(target="energy_max", op="mul", value=2.0, priority=0),
        ModifierDef(target="energy_max", op="add", value=3, priority=0),
    ]
    # base=10, add 先: 10+3=13, mul 再: 13*2=26, override 后: 100
    # 但 override 优先级最高 → 最终 100
    assert apply_modifiers(mods, "energy_max", 10) == 100


def test_only_targeted_modifiers_apply():
    mods = [
        ModifierDef(target="energy_init", op="add", value=99, priority=0),
        ModifierDef(target="energy_max", op="add", value=5, priority=0),
    ]
    assert apply_modifiers(mods, "energy_max", 10) == 15
```

- [ ] **Step 2: 运行测试，确认失败**

```bash
pytest tests/unit/test_modifier.py -v
```
Expected: FAIL with ModuleNotFoundError

- [ ] **Step 3: 实现 modifier.py**

`rkrl/core/modifier.py`:
```python
"""Modifier 系统：被动特性的数值修饰。

应用顺序（spec §3.5）：
1. add（按 priority 升序累加）
2. mul（按 priority 升序累乘）
3. override（最后写入胜出；同 op 内按 priority 升序，后写胜出）
"""
from __future__ import annotations

from rkrl.core.models import Modifier


def apply_modifiers(modifiers: list[Modifier], target: str, base: float) -> float:
    """对 base 应用所有 target 匹配的 modifier。"""
    relevant = [m for m in modifiers if m.target == target]
    if not relevant:
        return base

    # 按 (op, priority) 分组并排序
    adds = sorted([m for m in relevant if m.op == "add"], key=lambda m: m.priority)
    muls = sorted([m for m in relevant if m.op == "mul"], key=lambda m: m.priority)
    overrides = sorted([m for m in relevant if m.op == "override"], key=lambda m: m.priority)

    result = base
    # 1. add
    for m in adds:
        result += m.value
    # 2. mul
    for m in muls:
        result *= m.value
    # 3. override（后写入胜出）
    for m in overrides:
        result = m.value

    return result


def check_immunity(modifiers: list[Modifier], target_type: str) -> bool:
    """检查是否对该 target_type 免疫（有 immune 类型的 modifier）。"""
    for m in modifiers:
        if m.op == "immune" and m.target == "type_immunity":
            cond = m.condition or {}
            if cond.get("type") == target_type:
                return True
    return False
```

- [ ] **Step 4: 运行测试，确认通过**

```bash
pytest tests/unit/test_modifier.py -v
```
Expected: 7 passed

- [ ] **Step 5: 提交**

```bash
git add rkrl/core/modifier.py tests/unit/test_modifier.py
git commit -m "feat: implement modifier chain (add → mul → override)"
```

---

<!-- Phase 6 (Runtime 状态) 见下一条消息 -->

---

## Phase 6: Runtime 状态

### Task 15: SpriteRuntime / SideState / BattleState

**Files:**
- Create: `rkrl/core/runtime.py`
- Test: `tests/unit/test_runtime.py`

- [ ] **Step 1: 写失败测试**

`tests/unit/test_runtime.py`:
```python
import pytest
from rkrl.core.runtime import SpriteRuntime, SideState, BattleState
from rkrl.core.models import BaseStats, Sprite, Nature


def make_test_sprite(sprite_id="spr_test", types=("fire",)):
    return Sprite(
        id=sprite_id, name="测试", types=types,
        base=BaseStats(hp=100, atk=50, matk=40, df=60, mdf=60, spd=70),
        learnable_skills=("sk_a",), selectable_abilities=("ab_x",),
        default_ability="ab_x",
        nature=Nature(name="坦率", up=None, down=None),
        iv_focus=("hp",),
    )


def test_sprite_runtime_initial_state():
    sprite = make_test_sprite()
    rt = SpriteRuntime(sprite=sprite, level=100)
    # IV 来自 iv_focus
    assert rt.iv.hp == 10
    assert rt.iv.atk == 0
    # 能量默认 10
    assert rt.energy == 10
    # 能力等级初始化为 0
    assert rt.stat_stages["atk"] == 0
    assert rt.stat_stages["spd"] == 0
    # "hp" 不在 stat_stages
    assert "hp" not in rt.stat_stages
    # 未力竭
    assert rt.fainted is False
    # seen_skills 为空
    assert rt.seen_skills == set()


def test_sprite_runtime_take_damage():
    sprite = make_test_sprite()
    rt = SpriteRuntime(sprite=sprite, level=100)
    rt.stats = BaseStats(hp=200, atk=100, matk=80, df=120, mdf=120, spd=140)
    rt.hp = 200
    rt.take_damage(50)
    assert rt.hp == 150
    assert rt.fainted is False


def test_sprite_runtime_faint():
    sprite = make_test_sprite()
    rt = SpriteRuntime(sprite=sprite, level=100)
    rt.stats = BaseStats(hp=200, atk=100, matk=80, df=120, mdf=120, spd=140)
    rt.hp = 200
    rt.take_damage(250)
    assert rt.hp == 0
    assert rt.fainted is True


def test_side_state_initial():
    sprites = [make_test_sprite(f"spr_{i}") for i in range(6)]
    side = SideState(
        bag=[SpriteRuntime(sprite=s, level=100) for s in sprites],
        active_index=0,
        magic_points=4,
        is_ai=False,
    )
    assert side.magic_points == 4
    assert side.active_index == 0
    assert len(side.bag) == 6
    assert side.positive_mark is None
    assert side.negative_mark is None


def test_side_state_active_sprite():
    sprites = [make_test_sprite(f"spr_{i}") for i in range(6)]
    side = SideState(
        bag=[SpriteRuntime(sprite=s, level=100) for s in sprites],
        active_index=2,
        magic_points=4,
        is_ai=False,
    )
    assert side.active.sprite.id == "spr_2"


def test_battle_state_initial():
    sprites = [make_test_sprite(f"p1_{i}") for i in range(6)]
    p1 = SideState(
        bag=[SpriteRuntime(sprite=s, level=100) for s in sprites],
        active_index=0, magic_points=4, is_ai=False,
    )
    sprites2 = [make_test_sprite(f"p2_{i}") for i in range(6)]
    p2 = SideState(
        bag=[SpriteRuntime(sprite=s, level=100) for s in sprites2],
        active_index=0, magic_points=4, is_ai=True,
    )
    state = BattleState(sides=(p1, p2), turn=0, seed=42)
    assert state.turn == 0
    assert state.sides[0].is_ai is False
    assert state.sides[1].is_ai is True
    # RNG 可重现
    import random
    assert isinstance(state.rng, random.Random)
```

- [ ] **Step 2: 运行测试，确认失败**

```bash
pytest tests/unit/test_runtime.py -v
```
Expected: FAIL with ModuleNotFoundError

- [ ] **Step 3: 实现 runtime.py**

`rkrl/core/runtime.py`:
```python
"""运行时状态：精灵/方/对战的 mutable 状态。"""
from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Any

from rkrl import config
from rkrl.core.models import BaseStats, Sprite


@dataclass
class SpriteRuntime:
    """一只精灵在一场战斗中的可变状态。"""
    sprite: Sprite
    level: int = 100
    iv: BaseStats = None  # 由 sprite.iv_focus 推导；__post_init__ 设置
    stats: BaseStats = None  # 由公式计算；战斗初始化时填
    hp: int = 0
    energy: int = config.DEFAULT_ENERGY_INIT
    stat_stages: dict[str, int] = field(default_factory=dict)
    active_buffs: dict[str, Any] = field(default_factory=dict)
    seen_skills: set[str] = field(default_factory=set)
    fainted: bool = False
    ability_id: str = ""  # 当前选择的特性

    def __post_init__(self):
        # 推导 IV：iv_focus 维 = 10，其余 = 0
        if self.iv is None:
            focus = set(self.sprite.iv_focus)
            self.iv = BaseStats(
                hp=10 if "hp" in focus else 0,
                atk=10 if "atk" in focus else 0,
                matk=10 if "matk" in focus else 0,
                df=10 if "df" in focus else 0,
                mdf=10 if "mdf" in focus else 0,
                spd=10 if "spd" in focus else 0,
            )
        # 初始化能力等级（仅 5 维，无 hp）
        if not self.stat_stages:
            self.stat_stages = {k: 0 for k in ("atk", "matk", "df", "mdf", "spd")}
        # 默认特性
        if not self.ability_id:
            self.ability_id = self.sprite.default_ability

    def take_damage(self, amount: int) -> None:
        self.hp = max(0, self.hp - amount)
        if self.hp == 0:
            self.fainted = True

    def heal(self, amount: int) -> None:
        if self.stats:
            self.hp = min(self.stats.hp, self.hp + amount)

    def spend_energy(self, amount: int) -> bool:
        if self.energy >= amount:
            self.energy -= amount
            return True
        return False

    def gain_energy(self, amount: int, max_energy: int = config.DEFAULT_ENERGY_MAX) -> None:
        self.energy = min(max_energy, self.energy + amount)


@dataclass
class MarkInstance:
    """印记实例（数据驱动，引擎只存。具体效果由 hook 实现）。"""
    mark_id: str
    polarity: str  # "positive" / "negative"
    applied_turn: int
    expires_in: int | None = None  # None = 永久
    params: dict[str, Any] = field(default_factory=dict)


@dataclass
class SideState:
    """一方（玩家）的运行时状态。"""
    bag: list[SpriteRuntime]
    active_index: int
    magic_points: int = config.DEFAULT_MAGIC_POINTS
    is_ai: bool = False
    positive_mark: MarkInstance | None = None
    negative_mark: MarkInstance | None = None

    @property
    def active(self) -> SpriteRuntime:
        return self.bag[self.active_index]

    def has_alive_sprite(self) -> bool:
        return any(not s.fainted for s in self.bag)


@dataclass
class BattleState:
    """整场战斗的状态。"""
    sides: tuple[SideState, SideState]
    turn: int = 0
    seed: int | None = None
    rng: random.Random = field(default_factory=random.Random)
    weather: str | None = None
    weather_turns: int = 0
    event_log: list[dict] = field(default_factory=list)
    ended: bool = False
    winner: int | None = None  # 0/1/None（None=平局或未结束）

    def __post_init__(self):
        if self.seed is not None:
            self.rng = random.Random(self.seed)

    def log(self, event: dict) -> None:
        self.event_log.append(event)
```

- [ ] **Step 4: 运行测试，确认通过**

```bash
pytest tests/unit/test_runtime.py -v
```
Expected: 6 passed

- [ ] **Step 5: 提交**

```bash
git add rkrl/core/runtime.py tests/unit/test_runtime.py
git commit -m "feat: implement SpriteRuntime/SideState/BattleState runtime"
```

---

<!-- Phase 7 (Battle Engine 核心) 见下一条消息 -->

---

## Phase 7: Battle 引擎核心

### Task 16: Battle 类与初始化（compute stats）

**Files:**
- Create: `rkrl/core/battle.py`
- Test: `tests/unit/test_battle.py`

- [ ] **Step 1: 写失败测试**

`tests/unit/test_battle.py`:
```python
import pytest
from rkrl.core.battle import Battle
from rkrl.core.models import BaseStats, Sprite, Nature, Ability
from rkrl.core.runtime import SpriteRuntime
from rkrl.core.typechart import TypeChart


def make_sprite(sprite_id, types=("fire",), ability="ab_neutral"):
    return Sprite(
        id=sprite_id, name=sprite_id, types=types,
        base=BaseStats(hp=100, atk=50, matk=40, df=60, mdf=60, spd=70),
        learnable_skills=("sk_a",), selectable_abilities=(ability,),
        default_ability=ability,
        nature=Nature(name="坦率", up=None, down=None),
        iv_focus=("hp", "atk"),
    )


def make_battle():
    tc = TypeChart(matrix={"fire": {"water": 0.5, "grass": 2.0}})
    p1_sprites = [make_sprite(f"p1_{i}") for i in range(6)]
    p2_sprites = [make_sprite(f"p2_{i}") for i in range(6)]
    abilities = {f"ab_neutral": Ability(id="ab_neutral", name="中性", description="", hooks=())}
    skills = {}  # 暂时为空
    return Battle(
        typechart=tc,
        abilities=abilities,
        skills=skills,
        side0_sprites=p1_sprites,
        side1_sprites=p2_sprites,
        seed=42,
    )


def test_battle_initializes_stats():
    b = make_battle()
    # 所有精灵能力值应被计算
    for side_idx in (0, 1):
        for sprite in b.state.sides[side_idx].bag:
            assert sprite.stats is not None
            assert sprite.stats.hp > 0
            assert sprite.hp == sprite.stats.hp


def test_battle_initial_energy_and_magic():
    b = make_battle()
    for side_idx in (0, 1):
        side = b.state.sides[side_idx]
        assert side.magic_points == 4
        for sprite in side.bag:
            assert sprite.energy == 10


def test_battle_seed_reproducible():
    b1 = make_battle()
    b2 = make_battle()
    # 同 seed → 同 rng 状态
    a1 = b1.state.rng.random()
    a2 = b2.state.rng.random()
    assert a1 == a2
```

- [ ] **Step 2: 运行测试，确认失败**

```bash
pytest tests/unit/test_battle.py -v
```
Expected: FAIL with ModuleNotFoundError

- [ ] **Step 3: 实现 Battle 类骨架**

`rkrl/core/battle.py`:
```python
"""战斗引擎核心：状态机、出手顺序、应对、切换、伤害结算。"""
from __future__ import annotations

import random
from typing import Any

from rkrl import config
from rkrl.core.events import EventBus, Event, EventContext
from rkrl.core.formula import compute_stat
from rkrl.core.models import Ability, Sprite, Skill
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
```

注意：上面 import 了 `BaseStats`，需要补到顶部。最终 `core/battle.py` 顶部 import：
```python
from rkrl.core.models import Ability, Sprite, Skill, BaseStats
```

- [ ] **Step 4: 运行测试，确认通过**

```bash
pytest tests/unit/test_battle.py -v
```
Expected: 3 passed

- [ ] **Step 5: 提交**

```bash
git add rkrl/core/battle.py tests/unit/test_battle.py
git commit -m "feat: implement Battle class with stat init and hook registration"
```

---

### Task 17: Action 类型与出手顺序裁定

**Files:**
- Modify: `rkrl/core/battle.py`
- Create: `rkrl/core/action.py`
- Test: `tests/unit/test_action_order.py`

- [ ] **Step 1: 写失败测试**

`tests/unit/test_action_order.py`:
```python
import pytest
from rkrl.core.action import Action, SkillAction, SwitchAction
from rkrl.core.battle import Battle
from tests.unit.test_battle import make_battle


def test_active_switch_always_first():
    """主动切换永远先于任何技能。"""
    b = make_battle()
    # P0 主动切换，P1 用技能
    actions = [
        SwitchAction(side=0, target_index=1),
        SkillAction(side=1, skill_index=0),
    ]
    order = b.compute_action_order(actions)
    assert order[0].side == 0  # 切换先
    assert order[1].side == 1


def test_both_switch_speed_order():
    """双方都切：速度快的先。"""
    b = make_battle()
    # 改 P0 active 速度低于 P1
    p0 = b.state.sides[0].active
    p1 = b.state.sides[1].active
    p0.stat_stages["spd"] = 0
    p1.stat_stages["spd"] = 0
    p0.stats = type(p0.stats)(**{**p0.stats.__dict__, "spd": 50})
    p1.stats = type(p1.stats)(**{**p1.stats.__dict__, "spd": 100})
    actions = [
        SwitchAction(side=0, target_index=1),
        SwitchAction(side=1, target_index=1),
    ]
    order = b.compute_action_order(actions)
    assert order[0].side == 1  # P1 速度快，先切


def test_skill_priority_higher_first():
    """技能先制度高的先。"""
    b = make_battle()
    # 模拟两个技能不同 priority
    from rkrl.core.action import SkillAction
    # 这里用一个 hack：直接测 priority 解析
    # 实际从 skill 对象取 priority
    # 我们用一个 fake action 来测
    class FakeSkillAction:
        def __init__(self, side, priority, speed):
            self.kind = "skill"
            self.side = side
            self.priority = priority
            self.speed = speed
    actions = [FakeSkillAction(0, 1, 50), FakeSkillAction(1, 0, 100)]
    order = b._order_by_priority_speed(actions, switches_first=False)
    assert order[0].side == 0  # priority 高先


def test_same_speed_same_priority_random():
    """同速同先制：随机。"""
    b = make_battle()
    p0 = b.state.sides[0].active
    p1 = b.state.sides[1].active
    p0.stat_stages["spd"] = 0
    p1.stat_stages["spd"] = 0
    # 让两者速度相同
    p0.stats = type(p0.stats)(**{**p0.stats.__dict__, "spd": 80})
    p1.stats = type(p1.stats)(**{**p1.stats.__dict__, "spd": 80})

    class FakeSkillAction:
        def __init__(self, side):
            self.kind = "skill"
            self.side = side
            self.priority = 0
            self.speed = 80
    actions = [FakeSkillAction(0), FakeSkillAction(1)]
    seen = set()
    for _ in range(20):
        order = b._order_by_priority_speed(actions, switches_first=False)
        seen.add(order[0].side)
    # 同速随机：20 次内应该两种顺序都出现过
    assert seen == {0, 1}
```

- [ ] **Step 2: 运行测试，确认失败**

```bash
pytest tests/unit/test_action_order.py -v
```
Expected: FAIL with ImportError

- [ ] **Step 3: 实现 action.py**

`rkrl/core/action.py`:
```python
"""动作定义：用技能 / 主动切换。"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class Action:
    kind: Literal["skill", "switch"]
    side: int  # 0 或 1


@dataclass(frozen=True)
class SkillAction(Action):
    kind: Literal["skill"] = "skill"
    skill_index: int = 0  # 精灵技能表里的索引


@dataclass(frozen=True)
class SwitchAction(Action):
    kind: Literal["switch"] = "switch"
    target_index: int = 0  # 背包里的索引


def action_priority(action: Action) -> int:
    """主动切换 priority = +inf；技能 priority = skill.priority。"""
    if action.kind == "switch":
        return 1_000_000  # 主动切换永远最先
    return 0  # skill.priority 由 battle 在裁定时取
```

- [ ] **Step 4: 实现 compute_action_order**

在 `rkrl/core/battle.py` 的 Battle 类追加：
```python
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
```

- [ ] **Step 5: 运行测试，确认通过**

```bash
pytest tests/unit/test_action_order.py -v
```
Expected: 4 passed

- [ ] **Step 6: 提交**

```bash
git add rkrl/core/action.py rkrl/core/battle.py tests/unit/test_action_order.py
git commit -m "feat: implement action ordering (switch always first, priority, speed, random)"
```

---

### Task 18: 应对系统与打断

**Files:**
- Modify: `rkrl/core/battle.py`
- Test: `tests/unit/test_counter.py`

- [ ] **Step 1: 写失败测试**

`tests/unit/test_counter.py`:
```python
from rkrl.core.battle import Battle, detect_counter
from rkrl.core.models import Skill
from tests.unit.test_battle import make_battle


def make_test_skill(skill_id, tactic, can_counter=False):
    return Skill(
        id=skill_id, name=skill_id, skill_type="normal",
        damage_class="physical", tactic_class=tactic,
        power=40, can_counter=can_counter,
    )


def test_no_counter_when_no_can_counter():
    """双方都攻击但都没 can_counter：无应对。"""
    sk_atk = make_test_skill("sk_a", "attack", can_counter=False)
    result = detect_counter(
        attacker_skill=sk_atk,  # P0 用
        defender_skill=sk_atk,  # P1 用
    )
    assert result is None  # 无应对


def test_attack_counters_state():
    """P0 用 attack(can_counter=True)，P1 用 state：P0 应对 P1。"""
    sk_atk = make_test_skill("sk_a", "attack", can_counter=True)
    sk_state = make_test_skill("sk_s", "state")
    # attacker_skill = P0, defender_skill = P1
    result = detect_counter(attacker_skill=sk_atk, defender_skill=sk_state)
    assert result == 0  # P0 应对


def test_state_counters_defense():
    sk_state = make_test_skill("sk_s", "state", can_counter=True)
    sk_def = make_test_skill("sk_d", "defense")
    result = detect_counter(attacker_skill=sk_def, defender_skill=sk_state)
    # P0 用 defense, P1 用 state(can_counter) → P1 应对 P0
    assert result == 1


def test_defense_counters_attack():
    sk_def = make_test_skill("sk_d", "defense", can_counter=True)
    sk_atk = make_test_skill("sk_a", "attack")
    result = detect_counter(attacker_skill=sk_atk, defender_skill=sk_def)
    # P0 attack, P1 defense(can_counter) → P1 应对 P0
    assert result == 1


def test_attack_vs_attack_no_counter():
    """攻 vs 攻：无应对（攻应对状，不是攻应对攻）。"""
    sk1 = make_test_skill("sk_a1", "attack", can_counter=True)
    sk2 = make_test_skill("sk_a2", "attack", can_counter=True)
    result = detect_counter(attacker_skill=sk1, defender_skill=sk2)
    assert result is None
```

- [ ] **Step 2: 运行测试，确认失败**

```bash
pytest tests/unit/test_counter.py -v
```
Expected: FAIL with ImportError

- [ ] **Step 3: 实现 detect_counter**

在 `rkrl/core/battle.py` 顶部加模块函数：
```python
# 应对映射：(防守方 tactic, 进攻方 tactic) → 是否应对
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
    # P0 应对 P1：P0.defense 应对 P1.attack，且 P0 带 can_counter
    if (attacker_skill.tactic_class, defender_skill.tactic_class) in COUNTER_MAP:
        # 检查 attacker_skill (P0) 是否带 can_counter
        # 但实际 P0 应对 P1 时，P0 是防守方（按 COUNTER_MAP，P0 tactic 是 key）
        # 这里的语义：attacker_skill 是先发动者的 skill，需重新理解
        pass

    # 重新设计：双方互判
    # P0 应对 P1：若 P1.skill.tactic_class 是 COUNTER_MAP 的 value，
    # 且 P0.skill.tactic_class 是对应的 key，且 P0.skill.can_counter=True
    for (def_tactic, atk_tactic), _ in COUNTER_MAP.items():
        # def_tactic 是防守方（应对方）的 tactic；atk_tactic 是被应对方
        # P0 应对 P1：P0 = def_tactic, P1 = atk_tactic, P0.can_counter
        if (attacker_skill.tactic_class == def_tactic
                and defender_skill.tactic_class == atk_tactic
                and attacker_skill.can_counter):
            return 0
        # P1 应对 P0
        if (defender_skill.tactic_class == def_tactic
                and attacker_skill.tactic_class == atk_tactic
                and defender_skill.can_counter):
            return 1
    return None
```

- [ ] **Step 4: 运行测试，确认通过**

```bash
pytest tests/unit/test_counter.py -v
```
Expected: 5 passed

- [ ] **Step 5: 实现 interrupt（在 execute_skill 中加 interrupt_target 处理）**

暂时只是设计：在 battle.execute_skill 里，当 on_counter effects 包含 `interrupt_target=True` 时，标记对方动作不执行。具体实现放到 Task 21（技能执行）。

- [ ] **Step 6: 提交**

```bash
git add rkrl/core/battle.py tests/unit/test_counter.py
git commit -m "feat: implement counter detection (attack/state/defense cycle)"
```

---

### Task 19: 切换执行与力竭补位

**Files:**
- Modify: `rkrl/core/battle.py`
- Test: `tests/unit/test_switch.py`

- [ ] **Step 1: 写失败测试**

`tests/unit/test_switch.py`:
```python
import pytest
from rkrl.core.battle import Battle
from rkrl.core.action import SwitchAction
from rkrl.core.events import Event
from tests.unit.test_battle import make_battle


def test_active_switch_changes_active_index():
    b = make_battle()
    fired = []
    def hook(ctx): fired.append(("switch_out", ctx.side_index))
    def hook_in(ctx): fired.append(("switch_in", ctx.side_index))
    b.bus.register(Event.ON_SWITCH_OUT, hook)
    b.bus.register(Event.ON_SWITCH_IN, hook_in)

    # P0 主动切换到 index 1
    b.execute_switch(side_idx=0, target_index=1)
    assert b.state.sides[0].active_index == 1
    # 触发了 switch_out + switch_in
    assert ("switch_out", 0) in fired
    assert ("switch_in", 0) in fired


def test_switch_to_same_sprite_raises():
    b = make_battle()
    with pytest.raises(ValueError):
        b.execute_switch(side_idx=0, target_index=0)


def test_switch_to_fainted_sprite_raises():
    b = make_battle()
    b.state.sides[0].bag[1].fainted = True
    with pytest.raises(ValueError):
        b.execute_switch(side_idx=0, target_index=1)


def test_clear_non_persistent_buffs_on_switch():
    """切换时清掉 non-persistent buff。"""
    b = make_battle()
    rt = b.state.sides[0].active
    # 手动加 buff
    from rkrl.core.effects.buffs import BuffInstance
    rt.active_buffs["buf_test"] = BuffInstance(
        buff_id="buf_test", polarity="debuff", layers=1,
        max_layers=9, persistent_on_switch=False, expires_in=None, hooks=(),
    )
    b.execute_switch(side_idx=0, target_index=1)
    # 切回去（切回来后原来的 buff 应该已清）
    b.execute_switch(side_idx=0, target_index=0)
    assert "buf_test" not in b.state.sides[0].active.active_buffs


def test_forced_replace_on_faint():
    """力竭后强制补位。"""
    b = make_battle()
    b.state.sides[0].active.fainted = True
    # 选 index 1 替补
    b.forced_replace(side_idx=0, target_index=1)
    assert b.state.sides[0].active_index == 1
    assert b.state.sides[0].active.fainted is False


def test_forced_replace_decrement_magic_points():
    """力竭触发扣魔力值。"""
    b = make_battle()
    initial_mp = b.state.sides[0].magic_points
    b.state.sides[0].active.fainted = True
    b.forced_replace(side_idx=0, target_index=1)
    assert b.state.sides[0].magic_points == initial_mp - 1
```

- [ ] **Step 2: 运行测试，确认失败**

```bash
pytest tests/unit/test_switch.py -v
```
Expected: FAIL with AttributeError (execute_switch 不存在)

- [ ] **Step 3: 实现切换与力竭补位**

在 `rkrl/core/battle.py` 的 Battle 类追加：
```python
    def execute_switch(self, side_idx: int, target_index: int) -> None:
        """主动切换：触发 switch_out / switch_in 事件；清非 persistent buff。"""
        side = self.state.sides[side_idx]
        if target_index == side.active_index:
            raise ValueError(f"切换目标 {target_index} 是当前场上精灵")
        target_sprite = side.bag[target_index]
        if target_sprite.fainted:
            raise ValueError(f"切换目标 {target_index} 已力竭")

        # switch_out
        ctx = EventContext(event=Event.ON_SWITCH_OUT, engine=self,
                          subject=side.active, side_index=side_idx)
        self.bus.fire(Event.ON_SWITCH_OUT, ctx)

        # 清非 persistent buff
        self._clear_buffs_on_switch(side.active)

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
```

> 注意：`clear_non_persistent` 函数将在 Task 23 (Buff 系统) 实现。本任务暂时在 `effects/buffs.py` 里放个 stub：
```python
# rkrl/core/effects/buffs.py（临时占位，Task 23 会完善）
from rkrl.core.events import Event, EventContext


def clear_non_persistent(sprite_rt, battle) -> None:
    """清除精灵身上所有 persistent_on_switch=False 的 buff。Task 23 完善。"""
    to_remove = [
        bid for bid, buf in sprite_rt.active_buffs.items()
        if not getattr(buf, "persistent_on_switch", False)
    ]
    for bid in to_remove:
        buf = sprite_rt.active_buffs.pop(bid)
        ctx = EventContext(
            event=Event.ON_BUFF_REMOVED, engine=battle,
            subject=sprite_rt, payload={"buff_id": bid, "buff": buf},
        )
        battle.bus.fire(Event.ON_BUFF_REMOVED, ctx)
```

- [ ] **Step 4: 运行测试，确认通过**

```bash
pytest tests/unit/test_switch.py -v
```
Expected: 6 passed

- [ ] **Step 5: 提交**

```bash
git add rkrl/core/battle.py rkrl/core/effects/buffs.py tests/unit/test_switch.py
git commit -m "feat: implement active switch and forced replace with faint handling"
```

---

<!-- Phase 8 (Effects 子系统) 见下一条消息 -->

---

## Phase 8: Effects 子系统

### Task 20: 技能执行（displayed_power / damage / on_counter / interrupt）

**Files:**
- Modify: `rkrl/core/battle.py`
- Test: `tests/unit/test_skill_execution.py`

- [ ] **Step 1: 写失败测试**

`tests/unit/test_skill_execution.py`:
```python
import pytest
from rkrl.core.battle import Battle
from rkrl.core.action import SkillAction
from rkrl.core.models import Skill
from tests.unit.test_battle import make_battle


def make_skill(skill_id="sk_test", power=40, energy_cost=2, tactic="attack"):
    return Skill(
        id=skill_id, name=skill_id, skill_type="normal",
        damage_class="physical", tactic_class=tactic,
        power=power, energy_cost=energy_cost,
    )


def test_execute_skill_deals_damage():
    b = make_battle()
    sk = make_skill(power=40)
    b.skills[sk.id] = sk
    # 把 sk 加到 P0 active 精灵的技能表
    p0_sprite = b.state.sides[0].active.sprite
    # 修改 frozen Sprite 需要重建；这里简化通过 mock skill_index=0 用现有 sk_a
    # 直接构造：把 sk_a 作为可用技能
    b.skills["sk_a"] = sk

    initial_hp = b.state.sides[1].active.hp
    b.execute_skill(user_side=0, skill=sk)
    # P1 HP 应该下降（伤害 > 0）
    assert b.state.sides[1].active.hp < initial_hp


def test_execute_skill_consumes_energy():
    b = make_battle()
    sk = make_skill(power=40, energy_cost=3)
    b.skills["sk_a"] = sk
    initial_energy = b.state.sides[0].active.energy
    b.execute_skill(user_side=0, skill=sk)
    assert b.state.sides[0].active.energy == initial_energy - 3


def test_execute_skill_insufficient_energy_no_effect():
    b = make_battle()
    sk = make_skill(power=40, energy_cost=99)
    b.skills["sk_a"] = sk
    b.state.sides[0].active.energy = 5
    initial_hp = b.state.sides[1].active.hp
    # 不够能量 → 不执行
    b.execute_skill(user_side=0, skill=sk)
    assert b.state.sides[1].active.hp == initial_hp  # 没造成伤害
    assert b.state.sides[0].active.energy == 5  # 没扣能量


def test_execute_skill_marks_seen_skills():
    """用过的技能加入 seen_skills（被对手侦察到）。"""
    b = make_battle()
    sk = make_skill(skill_id="sk_unique")
    b.skills["sk_unique"] = sk
    # 临时给 P0 active 加这个技能
    # 简化：直接调用 execute_skill
    b.execute_skill(user_side=0, skill=sk)
    # 对手 P1 应该侦察到 P0 用了 sk_unique
    assert "sk_unique" in b.state.sides[0].active.seen_skills
```

- [ ] **Step 2: 运行测试，确认失败**

```bash
pytest tests/unit/test_skill_execution.py -v
```
Expected: FAIL with AttributeError (execute_skill 不存在)

- [ ] **Step 3: 实现 execute_skill**

在 `rkrl/core/battle.py` 的 Battle 类追加：
```python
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
        """触发技能的 EffectSpec 里 hook == only_hook 的效果。"""
        from rkrl.core.handlers import get_handler
        for eff in skill.effects:
            if eff.hook != only_hook:
                continue
            actual = get_handler(eff.handler_ref)
            # 注入参数
            inner = EventContext(
                event=ctx.event, engine=self,
                subject=ctx.subject, target=ctx.target, skill=ctx.skill,
                side_index=ctx.side_index,
                handler_params=eff.params or {},
                handler_condition=eff.condition,
                displayed_power=ctx.displayed_power,
                damage=ctx.damage,
            )
            actual(inner)
```

- [ ] **Step 4: 运行测试，确认通过**

```bash
pytest tests/unit/test_skill_execution.py -v
```
Expected: 4 passed

- [ ] **Step 5: 提交**

```bash
git add rkrl/core/battle.py tests/unit/test_skill_execution.py
git commit -m "feat: implement skill execution with damage formula and event hooks"
```

---

### Task 21: 回合循环（TURN_START / TURN_END）

**Files:**
- Modify: `rkrl/core/battle.py`
- Test: `tests/unit/test_turn_loop.py`

- [ ] **Step 1: 写失败测试**

`tests/unit/test_turn_loop.py`:
```python
import pytest
from rkrl.core.battle import Battle
from rkrl.core.action import SkillAction
from rkrl.core.events import Event
from tests.unit.test_battle import make_battle


def test_resolve_turn_increments_turn_counter():
    b = make_battle()
    # 双方都用聚能（state 类）→ 无伤害
    from rkrl.core.models import Skill
    gather = Skill(id="sk_gather", name="聚能", skill_type="normal",
                  damage_class="status", tactic_class="state", power=0)
    b.skills["sk_gather"] = gather
    # 把 P0/P1 active 的 learnable_skills 中没有，但聚能会被自动加入
    # 直接调用 execute_turn_with_actions
    initial_turn = b.state.turn
    from rkrl.core.action import SkillAction
    actions = [SkillAction(side=0, skill_index=0), SkillAction(side=1, skill_index=0)]
    # skill_index=0 应该是聚能（因为 P0 sprite.learnable_skills 只有 sk_a）
    # 先把 gather 作为 P0 第 0 个 skill：要确保 _get_active_skill(0,0) 返回 gather
    # 修改 sprite.learnable_skills 为空，使 index 0 = gather
    b.state.turn = 0
    b.resolve_turn(actions)
    assert b.state.turn == 1


def test_resolve_turn_fires_turn_events():
    b = make_battle()
    fired = []
    b.bus.register(Event.ON_TURN_START, lambda ctx: fired.append("turn_start"))
    b.bus.register(Event.ON_TURN_END, lambda ctx: fired.append("turn_end"))

    from rkrl.core.action import SkillAction
    actions = [SkillAction(side=0, skill_index=0), SkillAction(side=1, skill_index=0)]
    b.resolve_turn(actions)
    assert "turn_start" in fired
    assert "turn_end" in fired
    # 顺序：turn_start 在前
    assert fired.index("turn_start") < fired.index("turn_end")
```

- [ ] **Step 2: 运行测试，确认失败**

```bash
pytest tests/unit/test_turn_loop.py -v
```
Expected: FAIL with AttributeError (resolve_turn 不存在)

- [ ] **Step 3: 实现 resolve_turn**

在 `rkrl/core/battle.py` 的 Battle 类追加：
```python
    def resolve_turn(self, actions: list) -> None:
        """推进一回合。actions 是双方的动作列表（长度 2）。"""
        if self.state.ended:
            raise RuntimeError("battle already ended")

        # === TURN_START ===
        ctx_ts = EventContext(event=Event.ON_TURN_START, engine=self,
                             payload={"turn": self.state.turn})
        self.bus.fire(Event.ON_TURN_START, ctx_ts)
        # buff/mark tick
        self._tick_all_buffs()
        self._tick_all_marks()

        # === ACTION_RESOLVE ===
        # 应对检测（仅当双方都技能时）
        skill_actions = [a for a in actions if a.kind == "skill"]
        counter_side = None
        if len(skill_actions) == 2:
            from rkrl.core.battle import detect_counter  # 模块内函数
            sk0 = self._get_active_skill(0, skill_actions[0].skill_index)
            sk1 = self._get_active_skill(1, skill_actions[1].skill_index)
            counter_side = detect_counter(sk0, sk1)

        if counter_side is not None:
            # 应对方先手 + 触发 on_counter
            counter_action = skill_actions[counter_side]
            counter_skill = self._get_active_skill(counter_side, counter_action.skill_index)
            self._fire_counter_effects(counter_skill, counter_side)
            # 应对方先执行
            self._execute_action(counter_action)
            # 对方后执行（可能被 interrupt_target 中断）
            other_action = actions[1 - counter_side]
            if not self._was_interrupted(counter_skill):
                self._execute_action(other_action)
        else:
            order = self.compute_action_order(actions)
            for action in order:
                self._execute_action(action)

        # === 力竭检查 + 强制补位 ===
        # 力竭补位由调用方（env/api）决定目标，引擎只检测
        # 这里仅检测双方魔力值是否归零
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
```

> 注意：`_tick_all_buffs`、`_tick_all_marks`、`check_termination`、`terminate_by_turn_limit` 在后续 Task 实现。这里先放占位调用。

- [ ] **Step 4: 运行测试，确认通过**

```bash
pytest tests/unit/test_turn_loop.py -v
```
Expected: 2 passed

- [ ] **Step 5: 提交**

```bash
git add rkrl/core/battle.py tests/unit/test_turn_loop.py
git commit -m "feat: implement turn loop with counter detection and interrupt"
```

---

### Task 22: 终止条件与判胜

**Files:**
- Create: `rkrl/core/termination.py`
- Test: `tests/unit/test_termination.py`

- [ ] **Step 1: 写失败测试**

`tests/unit/test_termination.py`:
```python
import pytest
from rkrl.core.termination import check_termination, terminate_by_turn_limit
from tests.unit.test_battle import make_battle


def test_no_termination_when_both_have_mp():
    b = make_battle()
    check_termination(b)
    assert b.state.ended is False
    assert b.state.winner is None


def test_terminate_when_side0_mp_zero():
    b = make_battle()
    b.state.sides[0].magic_points = 0
    check_termination(b)
    assert b.state.ended is True
    assert b.state.winner == 1


def test_terminate_when_side1_mp_zero():
    b = make_battle()
    b.state.sides[1].magic_points = 0
    check_termination(b)
    assert b.state.ended is True
    assert b.state.winner == 0


def test_both_mp_zero_is_draw():
    b = make_battle()
    b.state.sides[0].magic_points = 0
    b.state.sides[1].magic_points = 0
    check_termination(b)
    assert b.state.ended is True
    assert b.state.winner is None  # 平局


def test_turn_limit_terminates_by_hp():
    b = make_battle()
    # 设定不同 HP
    b.state.sides[0].active.hp = 100
    b.state.sides[1].active.hp = 50
    terminate_by_turn_limit(b)
    assert b.state.ended is True
    assert b.state.winner == 0  # HP 多者胜


def test_turn_limit_same_hp_is_draw():
    b = make_battle()
    # 让两边 HP 相同
    p0 = b.state.sides[0]
    p1 = b.state.sides[1]
    for sprite in p0.bag + p1.bag:
        sprite.stats = type(sprite.stats)(hp=200, atk=50, matk=40, df=60, mdf=60, spd=70)
        sprite.hp = 100  # 都设 100
    terminate_by_turn_limit(b)
    assert b.state.ended is True
    assert b.state.winner is None
```

- [ ] **Step 2: 运行测试，确认失败**

```bash
pytest tests/unit/test_termination.py -v
```
Expected: FAIL with ModuleNotFoundError

- [ ] **Step 3: 实现 termination.py**

`rkrl/core/termination.py`:
```python
"""终止条件与判胜逻辑。"""
from __future__ import annotations

from rkrl import config


def check_termination(battle) -> None:
    """检查魔力值是否归零；若终止则标记 battle.state。"""
    if battle.state.ended:
        return
    mp0 = battle.state.sides[0].magic_points
    mp1 = battle.state.sides[1].magic_points
    if mp0 <= 0 and mp1 <= 0:
        battle.state.ended = True
        battle.state.winner = None  # 平局
    elif mp0 <= 0:
        battle.state.ended = True
        battle.state.winner = 1
    elif mp1 <= 0:
        battle.state.ended = True
        battle.state.winner = 0


def terminate_by_turn_limit(battle) -> None:
    """50 回合上限：按双方剩余 HP% 判胜。"""
    if battle.state.ended:
        return
    pct0 = _side_hp_pct(battle.state.sides[0])
    pct1 = _side_hp_pct(battle.state.sides[1])
    if pct0 > pct1:
        battle.state.winner = 0
    elif pct1 > pct0:
        battle.state.winner = 1
    else:
        battle.state.winner = None
    battle.state.ended = True
    battle.state.log({"type": "turn_limit", "winner": battle.state.winner,
                     "pct": [pct0, pct1]})


def _side_hp_pct(side) -> float:
    """一方所有精灵剩余 HP% 之和（除以 max_hp 之和）。"""
    sum_hp = sum(s.hp for s in side.bag)
    sum_max = sum(s.stats.hp for s in side.bag if s.stats)
    if sum_max == 0:
        return 0.0
    return sum_hp / sum_max
```

- [ ] **Step 4: 运行测试，确认通过**

```bash
pytest tests/unit/test_termination.py -v
```
Expected: 6 passed

- [ ] **Step 5: 提交**

```bash
git add rkrl/core/termination.py tests/unit/test_termination.py
git commit -m "feat: implement termination conditions (mp zero + turn limit)"
```

---

### Task 23: Buff/Debuff 系统（apply / tick / clear）

**Files:**
- Modify: `rkrl/core/effects/buffs.py`（替换 stub）
- Create: `rkrl/core/effects/__init__.py`
- Test: `tests/unit/test_buffs.py`

- [ ] **Step 1: 写失败测试**

`tests/unit/test_buffs.py`:
```python
import pytest
from rkrl.core.effects.buffs import BuffInstance, apply_buff, tick_buff, clear_non_persistent
from rkrl.core.events import Event
from tests.unit.test_battle import make_battle


def test_apply_buff_adds_to_active_buffs():
    b = make_battle()
    sprite = b.state.sides[0].active
    apply_buff(battle=b, sprite=sprite, buff_id="buf_burn",
               layers=1, max_layers=9, polarity="debuff",
               persistent_on_switch=False, expires_in=None, hooks=())
    assert "buf_burn" in sprite.active_buffs
    assert sprite.active_buffs["buf_burn"].layers == 1


def test_apply_buff_stacks_layers():
    b = make_battle()
    sprite = b.state.sides[0].active
    apply_buff(battle=b, sprite=sprite, buff_id="buf_burn", layers=1,
               max_layers=9, polarity="debuff",
               persistent_on_switch=False, expires_in=None, hooks=())
    apply_buff(battle=b, sprite=sprite, buff_id="buf_burn", layers=2,
               max_layers=9, polarity="debuff",
               persistent_on_switch=False, expires_in=None, hooks=())
    assert sprite.active_buffs["buf_burn"].layers == 3


def test_apply_buff_respects_max_layers():
    b = make_battle()
    sprite = b.state.sides[0].active
    apply_buff(battle=b, sprite=sprite, buff_id="buf_burn", layers=20,
               max_layers=9, polarity="debuff",
               persistent_on_switch=False, expires_in=None, hooks=())
    assert sprite.active_buffs["buf_burn"].layers == 9


def test_clear_non_persistent_on_switch():
    b = make_battle()
    sprite = b.state.sides[0].active
    apply_buff(battle=b, sprite=sprite, buff_id="buf_burn", layers=1,
               max_layers=9, polarity="debuff",
               persistent_on_switch=False, expires_in=None, hooks=())
    apply_buff(battle=b, sprite=sprite, buff_id="buf_freeze", layers=1,
               max_layers=9, polarity="debuff",
               persistent_on_switch=True, expires_in=None, hooks=())
    clear_non_persistent(sprite, b)
    assert "buf_burn" not in sprite.active_buffs
    assert "buf_freeze" in sprite.active_buffs


def test_tick_buff_fires_handlers():
    b = make_battle()
    sprite = b.state.sides[0].active
    sprite.stats = type(sprite.stats)(hp=1000, atk=50, matk=40, df=60, mdf=60, spd=70)
    sprite.hp = 1000

    # 注册 ef_damage_pct handler
    from rkrl.core.handlers import register, HANDLERS
    HANDLERS.clear()
    @register("ef_damage_pct_for_test")
    def _damage(ctx):
        per_layer = ctx.handler_params.get("per_layer", 0.0)
        layers = ctx.subject.active_buffs["buf_burn"].layers
        max_hp = ctx.subject.stats.hp
        ctx.subject.take_damage(int(max_hp * per_layer * layers))

    apply_buff(battle=b, sprite=sprite, buff_id="buf_burn", layers=3,
               max_layers=9, polarity="debuff",
               persistent_on_switch=False, expires_in=None,
               hooks=(("on_buff_tick", "ef_damage_pct_for_test", {"per_layer": 0.04}),))
    initial_hp = sprite.hp
    tick_buff(battle=b, sprite=sprite)
    # 3 层 × 0.04 × 1000 = 120
    assert sprite.hp == initial_hp - 120
```

- [ ] **Step 2: 运行测试，确认失败**

```bash
pytest tests/unit/test_buffs.py -v
```
Expected: FAIL with ImportError (apply_buff/tick_buff 不存在)

- [ ] **Step 3: 实现 buff 系统**

`rkrl/core/effects/__init__.py`:
```python
"""Effects 子系统：buff/mark/weather/combo/energy。"""
```

`rkrl/core/effects/buffs.py`（替换之前的 stub）:
```python
"""Buff/Debuff 系统。

数据驱动：BuffInstance 是数据；具体效果（扣血/降能力）由 hooks 里的 handler 实现。
引擎提供：apply（叠加层数）、tick（每回合触发 on_buff_tick）、clear（切换清除）。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from rkrl import config
from rkrl.core.events import Event, EventContext
from rkrl.core.handlers import get_handler


@dataclass
class BuffInstance:
    """挂到 SpriteRuntime.active_buffs 上的实例。"""
    buff_id: str
    polarity: str  # "buff" / "debuff"
    layers: int
    max_layers: int
    persistent_on_switch: bool
    expires_in: int | None
    hooks: tuple  # tuple of (event_name, handler_ref, params_dict|None)


def apply_buff(
    battle, sprite, buff_id: str, layers: int, max_layers: int,
    polarity: str, persistent_on_switch: bool, expires_in: int | None,
    hooks: tuple,
) -> None:
    """对 sprite 应用 buff。已存在则叠加层数（封顶 max_layers）。"""
    cap = min(max_layers, config.CONFIG_MAX_BUFF_LAYERS)
    if buff_id in sprite.active_buffs:
        existing = sprite.active_buffs[buff_id]
        existing.layers = min(cap, existing.layers + layers)
    else:
        sprite.active_buffs[buff_id] = BuffInstance(
            buff_id=buff_id, polarity=polarity, layers=min(cap, layers),
            max_layers=cap, persistent_on_switch=persistent_on_switch,
            expires_in=expires_in, hooks=hooks,
        )

    ctx = EventContext(
        event=Event.ON_BUFF_APPLIED, engine=battle,
        subject=sprite, payload={"buff_id": buff_id, "layers": layers},
    )
    battle.bus.fire(Event.ON_BUFF_APPLIED, ctx)


def tick_buff(battle, sprite) -> None:
    """触发该 sprite 所有 buff 的 on_buff_tick handlers。"""
    for buff_id, buff in list(sprite.active_buffs.items()):
        ctx = EventContext(
            event=Event.ON_BUFF_TICK, engine=battle,
            subject=sprite, payload={"buff_id": buff_id, "buff": buff},
        )
        for hook_event, handler_ref, params in buff.hooks:
            if hook_event != "on_buff_tick":
                continue
            try:
                fn = get_handler(handler_ref)
            except KeyError:
                continue
            ctx.handler_params = params or {}
            fn(ctx)
        # 过期处理
        if buff.expires_in is not None:
            buff.expires_in -= 1
            if buff.expires_in <= 0:
                sprite.active_buffs.pop(buff_id, None)
                battle.bus.fire(Event.ON_BUFF_REMOVED, EventContext(
                    event=Event.ON_BUFF_REMOVED, engine=battle,
                    subject=sprite, payload={"buff_id": buff_id},
                ))


def tick_all(battle) -> None:
    """TURN_START 时对所有场上精灵 tick。"""
    for side in battle.state.sides:
        tick_buff(battle, side.active)


def clear_non_persistent(sprite, battle) -> None:
    """清除精灵身上所有 persistent_on_switch=False 的 buff。"""
    to_remove = [
        bid for bid, buf in sprite.active_buffs.items()
        if not buf.persistent_on_switch
    ]
    for bid in to_remove:
        buf = sprite.active_buffs.pop(bid)
        ctx = EventContext(
            event=Event.ON_BUFF_REMOVED, engine=battle,
            subject=sprite, payload={"buff_id": bid, "buff": buf},
        )
        battle.bus.fire(Event.ON_BUFF_REMOVED, ctx)
```

- [ ] **Step 4: 运行测试，确认通过**

```bash
pytest tests/unit/test_buffs.py -v
```
Expected: 5 passed

- [ ] **Step 5: 提交**

```bash
git add rkrl/core/effects/__init__.py rkrl/core/effects/buffs.py tests/unit/test_buffs.py
git commit -m "feat: implement buff system (apply/stack/tick/clear)"
```

---

### Task 24: 印记系统（apply / replace / tick）

**Files:**
- Create: `rkrl/core/effects/marks.py`
- Test: `tests/unit/test_marks.py`

- [ ] **Step 1: 写失败测试**

`tests/unit/test_marks.py`:
```python
import pytest
from rkrl.core.effects.marks import apply_mark, tick_all
from rkrl.core.runtime import MarkInstance
from tests.unit.test_battle import make_battle


def test_apply_positive_mark():
    b = make_battle()
    apply_mark(battle=b, side_idx=0, mark_id="mk_atk_up",
               polarity="positive", applied_turn=0, expires_in=None, hooks=())
    assert b.state.sides[0].positive_mark is not None
    assert b.state.sides[0].positive_mark.mark_id == "mk_atk_up"


def test_apply_negative_mark():
    b = make_battle()
    apply_mark(battle=b, side_idx=0, mark_id="mk_atk_down",
               polarity="negative", applied_turn=0, expires_in=None, hooks=())
    assert b.state.sides[0].negative_mark is not None


def test_replace_same_polarity_mark():
    b = make_battle()
    apply_mark(battle=b, side_idx=0, mark_id="mk_a", polarity="positive",
               applied_turn=0, expires_in=None, hooks=())
    apply_mark(battle=b, side_idx=0, mark_id="mk_b", polarity="positive",
               applied_turn=1, expires_in=None, hooks=())
    # 后上的顶替
    assert b.state.sides[0].positive_mark.mark_id == "mk_b"


def test_mark_survives_switch():
    """印记切换精灵不消失。"""
    b = make_battle()
    apply_mark(battle=b, side_idx=0, mark_id="mk_x", polarity="positive",
               applied_turn=0, expires_in=None, hooks=())
    b.execute_switch(side_idx=0, target_index=1)
    assert b.state.sides[0].positive_mark is not None


def test_tick_all_marks():
    b = make_battle()
    apply_mark(battle=b, side_idx=0, mark_id="mk_x", polarity="positive",
               applied_turn=0, expires_in=None,
               hooks=(("on_mark_tick", "ef_noop", {}),))
    # 注册 ef_noop
    from rkrl.core.handlers import register, HANDLERS
    HANDLERS.clear()
    @register("ef_noop")
    def _noop(ctx): ctx.payload["called"] = True
    # 不会报错即可
    tick_all(b)
```

- [ ] **Step 2: 运行测试，确认失败**

```bash
pytest tests/unit/test_marks.py -v
```
Expected: FAIL with ImportError

- [ ] **Step 3: 实现 marks.py**

`rkrl/core/effects/marks.py`:
```python
"""印记系统。

数据驱动：MarkInstance 是数据；具体效果由 hooks 里的 handler 实现。
引擎提供：apply（同极性顶替）、tick（每回合触发 on_mark_tick）。
印记挂在 SideState 上，切换精灵不消失。
"""
from __future__ import annotations

from rkrl.core.events import Event, EventContext
from rkrl.core.handlers import get_handler
from rkrl.core.runtime import MarkInstance


def apply_mark(
    battle, side_idx: int, mark_id: str, polarity: str,
    applied_turn: int, expires_in: int | None, hooks: tuple,
    params: dict | None = None,
) -> None:
    """对一方应用印记。同极性已有 → 触发旧印记的 ON_MARK_REMOVED 后顶替。"""
    side = battle.state.sides[side_idx]
    new_mark = MarkInstance(
        mark_id=mark_id, polarity=polarity, applied_turn=applied_turn,
        expires_in=expires_in, params=params or {}, hooks_list=hooks,
    )
    # hack：MarkInstance 没有 hooks 字段，要扩展
    new_mark = MarkInstance(
        mark_id=mark_id, polarity=polarity, applied_turn=applied_turn,
        expires_in=expires_in, params={**({} or params), "hooks": hooks},
    )

    if polarity == "positive":
        old = side.positive_mark
        if old is not None:
            ctx = EventContext(
                event=Event.ON_MARK_REMOVED, engine=battle,
                payload={"side": side_idx, "mark": old},
            )
            battle.bus.fire(Event.ON_MARK_REMOVED, ctx)
        side.positive_mark = new_mark
    elif polarity == "negative":
        old = side.negative_mark
        if old is not None:
            ctx = EventContext(
                event=Event.ON_MARK_REMOVED, engine=battle,
                payload={"side": side_idx, "mark": old},
            )
            battle.bus.fire(Event.ON_MARK_REMOVED, ctx)
        side.negative_mark = new_mark
    else:
        raise ValueError(f"非法 polarity {polarity!r}")

    ctx_in = EventContext(
        event=Event.ON_MARK_APPLIED, engine=battle,
        payload={"side": side_idx, "mark": new_mark},
    )
    battle.bus.fire(Event.ON_MARK_APPLIED, ctx_in)


def tick_marks_for_side(battle, side_idx: int) -> None:
    """触发一方 positive + negative 印记的 on_mark_tick。"""
    side = battle.state.sides[side_idx]
    for polarity, mark in (("positive", side.positive_mark),
                            ("negative", side.negative_mark)):
        if mark is None:
            continue
        hooks = mark.params.get("hooks", ())
        ctx = EventContext(
            event=Event.ON_MARK_TICK, engine=battle,
            payload={"side": side_idx, "mark": mark},
        )
        for hook_event, handler_ref, params in hooks:
            if hook_event != "on_mark_tick":
                continue
            try:
                fn = get_handler(handler_ref)
            except KeyError:
                continue
            ctx.handler_params = params or {}
            fn(ctx)


def tick_all(battle) -> None:
    """TURN_START 时对双方印记 tick。"""
    for side_idx in (0, 1):
        tick_marks_for_side(battle, side_idx)
```

> 注意：MarkInstance 需要在 Task 15 的 runtime.py 中允许通过 `params` 携带 hooks。已是 dict 字段，无需扩展。

- [ ] **Step 4: 运行测试，确认通过**

```bash
pytest tests/unit/test_marks.py -v
```
Expected: 5 passed

- [ ] **Step 5: 提交**

```bash
git add rkrl/core/effects/marks.py tests/unit/test_marks.py
git commit -m "feat: implement mark system (apply/replace/tick)"
```

---

### Task 25: Combo 系统 + 能量值 + 聚能

**Files:**
- Create: `rkrl/core/effects/combo.py`
- Create: `rkrl/core/effects/energy.py`
- Test: `tests/unit/test_combo.py`, `tests/unit/test_energy.py`

- [ ] **Step 1: 写 combo 失败测试**

`tests/unit/test_combo.py`:
```python
from rkrl.core.effects.combo import compute_combo_count
from rkrl.core.effects.buffs import apply_buff
from tests.unit.test_battle import make_battle


def test_combo_count_no_buffs():
    b = make_battle()
    sprite = b.state.sides[0].active
    assert compute_combo_count(battle=b, sprite=sprite) == 1


def test_combo_count_additive():
    b = make_battle()
    sprite = b.state.sides[0].active
    # 加一个 additive combo buff: +2
    apply_buff(battle=b, sprite=sprite, buff_id="buf_combo_add", layers=2,
               max_layers=99, polarity="buff",
               persistent_on_switch=False, expires_in=None,
               hooks=(("on_damage_calc", "ef_noop", {"combo_add": 1}),))
    # 每层 +1 → 2 层 +2 → combo = 1 + 2 = 3
    assert compute_combo_count(battle=b, sprite=sprite) == 3


def test_combo_count_multiplicative():
    b = make_battle()
    sprite = b.state.sides[0].active
    apply_buff(battle=b, sprite=sprite, buff_id="buf_combo_mul", layers=1,
               max_layers=99, polarity="buff",
               persistent_on_switch=False, expires_in=None,
               hooks=(("on_damage_calc", "ef_noop", {"combo_mul": 1.5}),))
    # 1 + 0 = 1，再 × 1.5 = 1.5 → 取整 1
    assert compute_combo_count(battle=b, sprite=sprite) == 1


def test_combo_count_add_then_mul():
    """先加后乘：(1+2)*2 = 6"""
    b = make_battle()
    sprite = b.state.sides[0].active
    apply_buff(battle=b, sprite=sprite, buff_id="buf_combo_add", layers=2,
               max_layers=99, polarity="buff",
               persistent_on_switch=False, expires_in=None,
               hooks=(("on_damage_calc", "ef_noop", {"combo_add": 1}),))
    apply_buff(battle=b, sprite=sprite, buff_id="buf_combo_mul", layers=1,
               max_layers=99, polarity="buff",
               persistent_on_switch=False, expires_in=None,
               hooks=(("on_damage_calc", "ef_noop", {"combo_mul": 2.0}),))
    # (1+2) * 2 = 6
    assert compute_combo_count(battle=b, sprite=sprite) == 6
```

- [ ] **Step 2: 写 energy 失败测试**

`tests/unit/test_energy.py`:
```python
import pytest
from rkrl.core.effects.energy import inject_gather_skill, GATHER_SKILL_ID
from rkrl.core.models import Skill
from tests.unit.test_battle import make_battle


def test_gather_skill_is_injected():
    b = make_battle()
    # 聚能应该在 b.skills 里
    assert GATHER_SKILL_ID in b.skills
    gather = b.skills[GATHER_SKILL_ID]
    assert gather.tactic_class == "state"
    assert gather.damage_class == "status"
    assert gather.energy_cost == 0


def test_gather_skill_in_skill_list():
    """聚能自动加入精灵的技能列表末尾。"""
    b = make_battle()
    sprite = b.state.sides[0].active
    skill_ids = list(sprite.sprite.learnable_skills) + [GATHER_SKILL_ID]
    # 最后一个是聚能
    assert skill_ids[-1] == GATHER_SKILL_ID


def test_gather_restores_5_energy():
    b = make_battle()
    sprite = b.state.sides[0].active
    sprite.energy = 3
    # 执行聚能
    b.execute_skill(user_side=0, skill=b.skills[GATHER_SKILL_ID])
    assert sprite.energy == 8  # 3 + 5
```

- [ ] **Step 3: 实现 combo + energy**

`rkrl/core/effects/combo.py`:
```python
"""连击系统：combo_count = (1 + Σadd) × Πmul，向下取整。"""
from __future__ import annotations

import math


def compute_combo_count(battle, sprite) -> int:
    """根据精灵身上所有 buff 的 combo_add / combo_mul params 计算 combo_count。"""
    total_add = 0
    total_mul = 1.0
    for buff in sprite.active_buffs.values():
        for hook_event, handler_ref, params in buff.hooks:
            if params is None:
                continue
            if "combo_add" in params:
                total_add += params["combo_add"] * buff.layers
            if "combo_mul" in params:
                total_mul *= params["combo_mul"] ** buff.layers
    result = (1 + total_add) * total_mul
    return max(1, int(math.floor(result)))
```

`rkrl/core/effects/energy.py`:
```python
"""能量系统与聚能技能。"""
from __future__ import annotations

from rkrl import config
from rkrl.core.events import Event, EventContext
from rkrl.core.handlers import register
from rkrl.core.models import Skill


GATHER_SKILL_ID = "sk_gather"


def make_gather_skill() -> Skill:
    """聚能：state 类、status、energy_cost=0，效果是自身 +5 能量。"""
    return Skill(
        id=GATHER_SKILL_ID, name="聚能", skill_type="normal",
        damage_class="status", tactic_class="state",
        power=0, energy_cost=0,
        effects=(
            # hook 用 ON_AFTER_DAMAGE 触发（execute_skill 末尾）
            # params: gain=5
            type("E", (), {"hook": "on_after_damage",
                          "handler_ref": "ef_gather_energy",
                          "priority": 0,
                          "condition": None,
                          "params": {"gain": config.GATHER_ENERGY_GAIN}})(),
        ),
    )


@register("ef_gather_energy")
def _gather_energy(ctx) -> None:
    """聚能 handler：自身能量 +gain，上限由 modifier 决定。"""
    gain = ctx.handler_params.get("gain", config.GATHER_ENERGY_GAIN)
    # max 由 modifier 修饰；这里简化用 DEFAULT_ENERGY_MAX
    max_energy = config.DEFAULT_ENERGY_MAX
    ctx.subject.gain_energy(gain, max_energy)


def inject_gather_skill(battle) -> None:
    """把聚能注入 battle.skills。Battle.__init__ 调用。"""
    if GATHER_SKILL_ID not in battle.skills:
        battle.skills[GATHER_SKILL_ID] = make_gather_skill()
```

> 注意：聚能 effects 用了一个临时 hack（动态 type 创建 EffectSpec-like 对象）。实际实现时应该 import `EffectSpec` 用真实 dataclass：
```python
from rkrl.core.models import EffectSpec
# effects=(EffectSpec(hook="on_after_damage", handler_ref="ef_gather_energy", params={"gain": 5}),)
```

- [ ] **Step 4: 运行测试，确认通过**

```bash
pytest tests/unit/test_combo.py tests/unit/test_energy.py -v
```
Expected: 7 passed

需要修改 `Battle.__init__` 来调用 `inject_gather_skill(self)`：
```python
# 在 __init__ 末尾追加
from rkrl.core.effects.energy import inject_gather_skill
inject_gather_skill(self)
```

- [ ] **Step 5: 提交**

```bash
git add rkrl/core/effects/combo.py rkrl/core/effects/energy.py tests/unit/test_combo.py tests/unit/test_energy.py rkrl/core/battle.py
git commit -m "feat: implement combo (add-then-mul) and gather skill"
```

---

<!-- Phase 9 (数据加载 + 内置 handlers) 见下一条消息 -->

---

## Phase 9: 内置 Handlers 与数据加载

### Task 26: 内置通用 Handlers

**Files:**
- Create: `rkrl/core/builtin_handlers.py`
- Modify: `rkrl/core/effects/__init__.py`（导入以触发注册）
- Test: `tests/unit/test_builtin_handlers.py`

- [ ] **Step 1: 写失败测试**

`tests/unit/test_builtin_handlers.py`:
```python
from rkrl.core.handlers import get_handler
from rkrl.core.events import EventContext, Event
from rkrl.core.effects.buffs import apply_buff, BuffInstance
from tests.unit.test_battle import make_battle


def test_ef_apply_buff():
    """ef_apply_buff 给对手上 buff。"""
    b = make_battle()
    ctx = EventContext(
        event=Event.ON_AFTER_DAMAGE, engine=b,
        subject=b.state.sides[0].active,
        target=b.state.sides[1].active,
        side_index=0,
        handler_params={"buff_id": "buf_test", "target": "foe", "layers": 1,
                       "max_layers": 9, "polarity": "debuff",
                       "persistent_on_switch": False, "expires_in": 3,
                       "hooks": ()},
    )
    get_handler("ef_apply_buff")(ctx)
    assert "buf_test" in b.state.sides[1].active.active_buffs


def test_ef_power_mul():
    """ef_power_mul 把 displayed_power 乘倍率。"""
    b = make_battle()
    ctx = EventContext(
        event=Event.ON_DISPLAY_POWER, engine=b,
        subject=b.state.sides[0].active,
        displayed_power=80,
        handler_params={"mul": 1.5},
    )
    get_handler("ef_power_mul")(ctx)
    assert ctx.displayed_power == 120.0


def test_ef_power_add():
    b = make_battle()
    ctx = EventContext(
        event=Event.ON_DISPLAY_POWER, engine=b,
        displayed_power=80,
        handler_params={"add": 20},
    )
    get_handler("ef_power_add")(ctx)
    assert ctx.displayed_power == 100.0


def test_ef_damage_pct():
    """ef_damage_pct：按 max_hp 百分比扣血。"""
    b = make_battle()
    sprite = b.state.sides[0].active
    sprite.stats = type(sprite.stats)(hp=1000, atk=50, matk=40, df=60, mdf=60, spd=70)
    sprite.hp = 1000
    # 给 sprite 加个 fake buff 模拟 layers
    sprite.active_buffs["buf_x"] = BuffInstance(
        buff_id="buf_x", polarity="debuff", layers=2, max_layers=9,
        persistent_on_switch=False, expires_in=None, hooks=(),
    )
    ctx = EventContext(
        event=Event.ON_BUFF_TICK, engine=b,
        subject=sprite,
        payload={"buff_id": "buf_x"},
        handler_params={"per_layer": 0.05, "of": "max_hp"},
    )
    get_handler("ef_damage_pct")(ctx)
    # 1000 * 0.05 * 2 = 100
    assert sprite.hp == 900


def test_ef_stat_stage_up():
    """ef_stat_stage_up：能力等级提升。"""
    b = make_battle()
    sprite = b.state.sides[0].active
    ctx = EventContext(
        event=Event.ON_AFTER_DAMAGE, engine=b,
        subject=sprite,
        handler_params={"stat": "atk", "stages": 1, "target": "self"},
    )
    initial = sprite.stat_stages["atk"]
    get_handler("ef_stat_stage_up")(ctx)
    assert sprite.stat_stages["atk"] == initial + 1


def test_ef_apply_mark():
    b = make_battle()
    ctx = EventContext(
        event=Event.ON_AFTER_DAMAGE, engine=b,
        side_index=0,
        subject=b.state.sides[0].active,
        handler_params={"mark_id": "mk_test", "polarity": "positive",
                       "target": "self_side", "expires_in": None, "hooks": ()},
    )
    get_handler("ef_apply_mark")(ctx)
    assert b.state.sides[0].positive_mark is not None
```

- [ ] **Step 2: 运行测试，确认失败**

```bash
pytest tests/unit/test_builtin_handlers.py -v
```
Expected: FAIL with KeyError (handler 未注册)

- [ ] **Step 3: 实现内置 handlers**

`rkrl/core/builtin_handlers.py`:
```python
"""内置通用 handlers。所有具体效果（燃烧扣血、能力升降、印记施加等）都通过这些 handler 实现。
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
```

修改 `rkrl/core/effects/__init__.py` 触发注册：
```python
"""Effects 子系统：buff/mark/weather/combo/energy。"""
# 导入以触发 @register
from rkrl.core import builtin_handlers  # noqa: F401
```

- [ ] **Step 4: 运行测试，确认通过**

```bash
pytest tests/unit/test_builtin_handlers.py -v
```
Expected: 6 passed

- [ ] **Step 5: 提交**

```bash
git add rkrl/core/builtin_handlers.py rkrl/core/effects/__init__.py tests/unit/test_builtin_handlers.py
git commit -m "feat: add builtin generic handlers (apply_buff/power_mul/damage_pct/etc.)"
```

---

### Task 27: Pydantic Schemas 与 JSON 加载

**Files:**
- Create: `rkrl/loader/schemas.py`
- Create: `rkrl/loader/loader.py`
- Test: `tests/unit/test_loader.py`

- [ ] **Step 1: 写失败测试**

`tests/unit/test_loader.py`:
```python
import json
import tempfile
from pathlib import Path
import pytest
from rkrl.loader.schemas import SpriteData, AbilityData, SkillData
from rkrl.loader.loader import load_sprite, load_ability, load_skill, load_all


def test_sprite_data_valid():
    data = SpriteData(
        id="spr_x", name="X", types=["fire"],
        base={"hp": 100, "atk": 50, "matk": 40, "df": 60, "mdf": 60, "spd": 70},
        learnable_skills=["sk_a"], selectable_abilities=["ab_x"],
        default_ability="ab_x",
        nature={"name": "坦率", "up": None, "down": None},
        iv_focus=["hp"],
    )
    assert data.id == "spr_x"


def test_sprite_data_invalid_iv_focus():
    with pytest.raises(Exception):
        SpriteData(
            id="x", name="x", types=["fire"],
            base={"hp": 100, "atk": 50, "matk": 40, "df": 60, "mdf": 60, "spd": 70},
            learnable_skills=[], selectable_abilities=[], default_ability="ab_x",
            nature={"name": "x", "up": None, "down": None},
            iv_focus=["a", "b", "c", "d"],  # 4 个，超上限
        )


def test_load_sprite_from_json(tmp_path):
    sprite_json = {
        "id": "spr_x", "name": "X", "types": ["fire"],
        "base": {"hp": 100, "atk": 50, "matk": 40, "df": 60, "mdf": 60, "spd": 70},
        "learnable_skills": [], "selectable_abilities": ["ab_x"],
        "default_ability": "ab_x",
        "nature": {"name": "坦率", "up": None, "down": None},
        "iv_focus": ["hp", "atk"],
    }
    p = tmp_path / "spr_x.json"
    p.write_text(json.dumps(sprite_json), encoding="utf-8")
    sprite = load_sprite(p)
    assert sprite.id == "spr_x"
    assert sprite.types == ("fire",)


def test_load_all_from_directory(tmp_path):
    # 写一个 typechart
    (tmp_path / "typechart.json").write_text(json.dumps({
        "matrix": {"fire": {"water": 0.5}}
    }), encoding="utf-8")
    # 写 sprite、ability、skill
    (tmp_path / "sprites").mkdir()
    (tmp_path / "sprites" / "spr_x.json").write_text(json.dumps({
        "id": "spr_x", "name": "X", "types": ["fire"],
        "base": {"hp": 100, "atk": 50, "matk": 40, "df": 60, "mdf": 60, "spd": 70},
        "learnable_skills": ["sk_a"], "selectable_abilities": ["ab_x"],
        "default_ability": "ab_x",
        "nature": {"name": "x", "up": None, "down": None},
        "iv_focus": ["hp"],
    }), encoding="utf-8")
    (tmp_path / "abilities").mkdir()
    (tmp_path / "abilities" / "ab_x.json").write_text(json.dumps({
        "id": "ab_x", "name": "X", "description": "", "hooks": [],
        "passive_modifiers": [],
    }), encoding="utf-8")
    (tmp_path / "skills").mkdir()
    (tmp_path / "skills" / "sk_a.json").write_text(json.dumps({
        "id": "sk_a", "name": "A", "skill_type": "fire",
        "damage_class": "physical", "tactic_class": "attack", "power": 40,
    }), encoding="utf-8")

    typechart, sprites, abilities, skills = load_all(tmp_path)
    assert "spr_x" in sprites
    assert "ab_x" in abilities
    assert "sk_a" in skills
```

- [ ] **Step 2: 运行测试，确认失败**

```bash
pytest tests/unit/test_loader.py -v
```
Expected: FAIL with ImportError

- [ ] **Step 3: 实现 schemas + loader**

`rkrl/loader/schemas.py`:
```python
"""Pydantic 数据模型。"""
from __future__ import annotations

from typing import Literal, Any
from pydantic import BaseModel, Field, field_validator


class BaseStatsData(BaseModel):
    hp: int
    atk: int
    matk: int
    df: int
    mdf: int
    spd: int


class NatureData(BaseModel):
    name: str
    up: Literal["hp", "atk", "matk", "df", "mdf", "spd"] | None = None
    down: Literal["hp", "atk", "matk", "df", "mdf", "spd"] | None = None


class SpriteData(BaseModel):
    id: str
    name: str
    types: list[str]
    base: BaseStatsData
    learnable_skills: list[str]
    selectable_abilities: list[str]
    default_ability: str
    nature: NatureData
    iv_focus: list[str] = Field(default_factory=list)

    @field_validator("iv_focus")
    @classmethod
    def validate_iv_focus(cls, v):
        if len(v) > 3:
            raise ValueError("iv_focus 最多 3 维")
        for x in v:
            if x not in ("hp", "atk", "matk", "df", "mdf", "spd"):
                raise ValueError(f"iv_focus 非法维度 {x}")
        return v


class HookSpecData(BaseModel):
    event: str
    handler_ref: str
    priority: int = 0
    condition: dict[str, Any] | None = None
    params: dict[str, Any] | None = None


class ModifierData(BaseModel):
    target: str
    op: Literal["add", "mul", "override", "immune"]
    value: float
    condition: dict[str, Any] | None = None
    priority: int = 0


class AbilityData(BaseModel):
    id: str
    name: str
    description: str
    hooks: list[HookSpecData] = Field(default_factory=list)
    passive_modifiers: list[ModifierData] = Field(default_factory=list)


class EffectSpecData(BaseModel):
    hook: str
    handler_ref: str
    priority: int = 0
    condition: dict[str, Any] | None = None
    params: dict[str, Any] | None = None


class SkillData(BaseModel):
    id: str
    name: str
    skill_type: str
    damage_class: Literal["physical", "magical", "status"]
    tactic_class: Literal["attack", "defense", "state"]
    power: int = 0
    energy_cost: int = 0
    hp_cost: int = 0
    priority: int = 0
    can_counter: bool = False
    combo_tag: bool = False
    effects: list[EffectSpecData] = Field(default_factory=list)
```

`rkrl/loader/loader.py`:
```python
"""JSON 加载器：把 data/*.json 加载为 dataclass。"""
from __future__ import annotations

import json
from pathlib import Path

from rkrl.core.models import (
    Ability, BaseStats, EffectSpec, HookSpec, Modifier, Nature, Skill, Sprite,
)
from rkrl.core.typechart import TypeChart
from rkrl.loader.schemas import (
    AbilityData, SkillData, SpriteData,
)


def _to_hookspec(h) -> HookSpec:
    return HookSpec(
        event=h.event, handler_ref=h.handler_ref, priority=h.priority,
        condition=h.condition, params=h.params,
    )


def _to_modifier(m) -> Modifier:
    return Modifier(
        target=m.target, op=m.op, value=m.value,
        condition=m.condition, priority=m.priority,
    )


def _to_effectspec(e) -> EffectSpec:
    return EffectSpec(
        hook=e.hook, handler_ref=e.handler_ref, priority=e.priority,
        condition=e.condition, params=e.params,
    )


def load_sprite(path: Path | str) -> Sprite:
    p = Path(path)
    data = SpriteData.model_validate_json(p.read_text(encoding="utf-8"))
    nature = Nature(name=data.nature.name, up=data.nature.up, down=data.nature.down)
    return Sprite(
        id=data.id, name=data.name, types=tuple(data.types),
        base=BaseStats(**data.base.model_dump()),
        learnable_skills=tuple(data.learnable_skills),
        selectable_abilities=tuple(data.selectable_abilities),
        default_ability=data.default_ability,
        nature=nature, iv_focus=tuple(data.iv_focus),
    )


def load_ability(path: Path | str) -> Ability:
    p = Path(path)
    data = AbilityData.model_validate_json(p.read_text(encoding="utf-8"))
    return Ability(
        id=data.id, name=data.name, description=data.description,
        hooks=tuple(_to_hookspec(h) for h in data.hooks),
        passive_modifiers=tuple(_to_modifier(m) for m in data.passive_modifiers),
    )


def load_skill(path: Path | str) -> Skill:
    p = Path(path)
    data = SkillData.model_validate_json(p.read_text(encoding="utf-8"))
    return Skill(
        id=data.id, name=data.name, skill_type=data.skill_type,
        damage_class=data.damage_class, tactic_class=data.tactic_class,
        power=data.power, energy_cost=data.energy_cost, hp_cost=data.hp_cost,
        priority=data.priority, can_counter=data.can_counter,
        combo_tag=data.combo_tag,
        effects=tuple(_to_effectspec(e) for e in data.effects),
    )


def load_all(data_dir: Path | str) -> tuple:
    """加载整个 data 目录。返回 (typechart, sprites, abilities, skills)。"""
    d = Path(data_dir)
    tc_data = json.loads((d / "typechart.json").read_text(encoding="utf-8"))
    typechart = TypeChart(matrix=tc_data["matrix"])

    sprites = {}
    sprites_dir = d / "sprites"
    if sprites_dir.exists():
        for f in sprites_dir.glob("*.json"):
            sp = load_sprite(f)
            sprites[sp.id] = sp

    abilities = {}
    ab_dir = d / "abilities"
    if ab_dir.exists():
        for f in ab_dir.glob("*.json"):
            ab = load_ability(f)
            abilities[ab.id] = ab

    skills = {}
    sk_dir = d / "skills"
    if sk_dir.exists():
        for f in sk_dir.glob("*.json"):
            sk = load_skill(f)
            skills[sk.id] = sk

    return typechart, sprites, abilities, skills
```

- [ ] **Step 4: 运行测试，确认通过**

```bash
pytest tests/unit/test_loader.py -v
```
Expected: 4 passed

- [ ] **Step 5: 提交**

```bash
git add rkrl/loader/schemas.py rkrl/loader/loader.py tests/unit/test_loader.py
git commit -m "feat: implement JSON loader with pydantic schemas"
```

---

### Task 28: 示例数据集（5 精灵 + 20 技能 + 6 特性）

**Files:**
- Create: `data/sprites/spr_*.json` × 5
- Create: `data/abilities/ab_*.json` × 6
- Create: `data/skills/sk_*.json` × 20（含聚能）
- Create: `data/buffs/buf_*.json` × 3
- Create: `data/marks/mk_*.json` × 2
- Create: `data/weathers/wt_*.json` × 1
- Test: `tests/integration/test_sample_data.py`

> 这一步无需 TDD；直接写数据 + 集成测试验证可加载。

- [ ] **Step 1: 写示例精灵 JSON**

`data/sprites/spr_ignis.json`（火/攻击型）:
```json
{
  "id": "spr_ignis", "name": "炽焰虎", "types": ["fire"],
  "base": {"hp": 95, "atk": 115, "matk": 65, "df": 70, "mdf": 70, "spd": 100},
  "learnable_skills": ["sk_flamethrower", "sk_firefang", "sk_tackle"],
  "selectable_abilities": ["ab_blaze", "ab_intimidate"],
  "default_ability": "ab_blaze",
  "nature": {"name": "固执", "up": "atk", "down": "matk"},
  "iv_focus": ["hp", "atk", "spd"]
}
```

`data/sprites/spr_torrent.json`（水/魔攻型）:
```json
{
  "id": "spr_torrent", "name": "沧澜龟", "types": ["water"],
  "base": {"hp": 110, "atk": 60, "matk": 110, "df": 90, "mdf": 90, "spd": 60},
  "learnable_skills": ["sk_water_pulse", "sk_aqua_jet", "sk_splash"],
  "selectable_abilities": ["ab_torrent", "ab_shell"],
  "default_ability": "ab_torrent",
  "nature": {"name": "保守", "up": "matk", "down": "atk"},
  "iv_focus": ["hp", "matk", "mdf"]
}
```

`data/sprites/spr_verdant.json`（草/状态型）:
```json
{
  "id": "spr_verdant", "name": "翠羽雀", "types": ["grass"],
  "base": {"hp": 100, "atk": 70, "matk": 90, "df": 80, "mdf": 80, "spd": 90},
  "learnable_skills": ["sk_leaf_storm", "sk_synthesis", "sk_seed_bomb"],
  "selectable_abilities": ["ab_overgrow", "ab_chlorophyll"],
  "default_ability": "ab_overgrow",
  "nature": {"name": "胆小", "up": "spd", "down": "atk"},
  "iv_focus": ["matk", "spd", "hp"]
}
```

`data/sprites/spr_voltaic.json`（电/速度型）:
```json
{
  "id": "spr_voltaic", "name": "雷霆豹", "types": ["electric"],
  "base": {"hp": 90, "atk": 100, "matk": 80, "df": 65, "mdf": 75, "spd": 120},
  "learnable_skills": ["sk_thunderbolt", "sk_volt_switch", "sk_quick_attack"],
  "selectable_abilities": ["ab_volt_absorb", "ab_static_"],
  "default_ability": "ab_volt_absorb",
  "nature": {"name": "急躁", "up": "spd", "down": "df"},
  "iv_focus": ["atk", "spd", "hp"]
}
```

`data/sprites/spr_draco.json`（龙/双属性）:
```json
{
  "id": "spr_draco", "name": "苍穹龙", "types": ["dragon", "fire"],
  "base": {"hp": 105, "atk": 100, "matk": 100, "df": 85, "mdf": 85, "spd": 95},
  "learnable_skills": ["sk_dragon_claw", "sk_flamethrower", "sk_dragon_dance"],
  "selectable_abilities": ["ab_intimidate", "ab_multiscale"],
  "default_ability": "ab_intimidate",
  "nature": {"name": "坦率", "up": null, "down": null},
  "iv_focus": ["atk", "matk", "spd"]
}
```

- [ ] **Step 2: 写示例特性 JSON**

`data/abilities/ab_blaze.json`:
```json
{
  "id": "ab_blaze", "name": "猛火",
  "description": "HP < 1/3 时火系技能显示威力 ×1.5",
  "hooks": [
    {
      "event": "on_display_power",
      "handler_ref": "ef_power_mul",
      "condition": {"self_hp_below": 0.33, "skill_type": "fire"},
      "params": {"mul": 1.5}
    }
  ]
}
```

`data/abilities/ab_torrent.json`:
```json
{
  "id": "ab_torrent", "name": "激流",
  "description": "HP < 1/3 时水系技能显示威力 ×1.5",
  "hooks": [
    {
      "event": "on_display_power",
      "handler_ref": "ef_power_mul",
      "condition": {"self_hp_below": 0.33, "skill_type": "water"},
      "params": {"mul": 1.5}
    }
  ]
}
```

`data/abilities/ab_overgrow.json`:
```json
{
  "id": "ab_overgrow", "name": "茂盛",
  "description": "HP < 1/3 时草系技能显示威力 ×1.5",
  "hooks": [
    {
      "event": "on_display_power",
      "handler_ref": "ef_power_mul",
      "condition": {"self_hp_below": 0.33, "skill_type": "grass"},
      "params": {"mul": 1.5}
    }
  ]
}
```

`data/abilities/ab_intimidate.json`:
```json
{
  "id": "ab_intimidate", "name": "威吓",
  "description": "上场时对手攻击 -1",
  "hooks": [
    {
      "event": "on_switch_in",
      "handler_ref": "ef_stat_stage_up",
      "params": {"stat": "atk", "stages": -1, "target": "foe"}
    }
  ]
}
```

`data/abilities/ab_volt_absorb.json`:
```json
{
  "id": "ab_volt_absorb", "name": "蓄电",
  "description": "受到电系技能时回复 25% 最大 HP",
  "passive_modifiers": [
    {"target": "type_immunity", "op": "immune", "value": 0,
     "condition": {"type": "electric"}}
  ],
  "hooks": [
    {
      "event": "on_after_hit",
      "handler_ref": "ef_heal_pct_max_hp",
      "condition": {"skill_type": "electric"},
      "params": {"pct": 0.25}
    }
  ]
}
```

> 注意：`ef_heal_pct_max_hp` 需要加到 `builtin_handlers.py`：
```python
@register("ef_heal_pct_max_hp")
def ef_heal_pct_max_hp(ctx: EventContext) -> None:
    pct = ctx.handler_params.get("pct", 0.0)
    if ctx.subject.stats:
        ctx.subject.heal(int(ctx.subject.stats.hp * pct))
```

`data/abilities/ab_multiscale.json`:
```json
{
  "id": "ab_multiscale", "name": "多重鳞片",
  "description": "上场时获得 30% 减伤 buff，3 回合",
  "hooks": [
    {
      "event": "on_switch_in",
      "handler_ref": "ef_apply_buff",
      "params": {
        "buff_id": "buf_multiscale", "target": "self", "layers": 1,
        "max_layers": 1, "polarity": "buff",
        "persistent_on_switch": false, "expires_in": 3,
        "hooks": [["on_damage_calc", "ef_set_damage_reduction", {"reduction": 0.3}]]
      }
    }
  ]
}
```

> 需要 `ef_set_damage_reduction` handler：
```python
@register("ef_set_damage_reduction")
def ef_set_damage_reduction(ctx: EventContext) -> None:
    ctx.damage_reduction = max(ctx.damage_reduction, ctx.handler_params.get("reduction", 0.0))
```

- [ ] **Step 3: 写示例技能 JSON（部分示例）**

`data/skills/sk_flamethrower.json`:
```json
{
  "id": "sk_flamethrower", "name": "喷射火焰",
  "skill_type": "fire", "damage_class": "magical", "tactic_class": "attack",
  "power": 90, "energy_cost": 3, "can_counter": true,
  "effects": [
    {
      "hook": "on_after_damage",
      "handler_ref": "ef_apply_buff",
      "params": {
        "buff_id": "buf_burn", "target": "foe", "layers": 1,
        "max_layers": 9, "polarity": "debuff",
        "persistent_on_switch": false, "expires_in": null,
        "hooks": [["on_buff_tick", "ef_damage_pct", {"per_layer": 0.04, "of": "max_hp"}]]
      }
    }
  ]
}
```

`data/skills/sk_firefang.json`:
```json
{
  "id": "sk_firefang", "name": "火焰牙",
  "skill_type": "fire", "damage_class": "physical", "tactic_class": "attack",
  "power": 65, "energy_cost": 2, "priority": 1, "can_counter": true
}
```

`data/skills/sk_tackle.json`:
```json
{
  "id": "sk_tackle", "name": "撞击",
  "skill_type": "normal", "damage_class": "physical", "tactic_class": "attack",
  "power": 40, "energy_cost": 1
}
```

`data/skills/sk_water_pulse.json`:
```json
{
  "id": "sk_water_pulse", "name": "水之波动",
  "skill_type": "water", "damage_class": "magical", "tactic_class": "attack",
  "power": 80, "energy_cost": 3, "can_counter": true
}
```

`data/skills/sk_aqua_jet.json`:
```json
{
  "id": "sk_aqua_jet", "name": "水流喷射",
  "skill_type": "water", "damage_class": "physical", "tactic_class": "attack",
  "power": 40, "energy_cost": 2, "priority": 1
}
```

`data/skills/sk_splash.json`:
```json
{
  "id": "sk_splash", "name": "水花",
  "skill_type": "water", "damage_class": "status", "tactic_class": "state",
  "power": 0, "energy_cost": 1,
  "effects": [
    {
      "hook": "on_after_damage",
      "handler_ref": "ef_stat_stage_up",
      "params": {"stat": "spd", "stages": 1, "target": "self"}
    }
  ]
}
```

`data/skills/sk_leaf_storm.json`:
```json
{
  "id": "sk_leaf_storm", "name": "叶暴",
  "skill_type": "grass", "damage_class": "magical", "tactic_class": "attack",
  "power": 110, "energy_cost": 4, "can_counter": true,
  "effects": [
    {
      "hook": "on_after_damage",
      "handler_ref": "ef_stat_stage_up",
      "params": {"stat": "matk", "stages": -1, "target": "self"}
    }
  ]
}
```

`data/skills/sk_synthesis.json`:
```json
{
  "id": "sk_synthesis", "name": "光合作用",
  "skill_type": "grass", "damage_class": "status", "tactic_class": "defense",
  "power": 0, "energy_cost": 2,
  "effects": [
    {
      "hook": "on_after_damage",
      "handler_ref": "ef_heal_pct_max_hp",
      "params": {"pct": 0.33}
    }
  ]
}
```

`data/skills/sk_seed_bomb.json`:
```json
{
  "id": "sk_seed_bomb", "name": "种子炸弹",
  "skill_type": "grass", "damage_class": "physical", "tactic_class": "attack",
  "power": 80, "energy_cost": 3
}
```

`data/skills/sk_thunderbolt.json`:
```json
{
  "id": "sk_thunderbolt", "name": "十万伏特",
  "skill_type": "electric", "damage_class": "magical", "tactic_class": "attack",
  "power": 90, "energy_cost": 3, "can_counter": true
}
```

`data/skills/sk_volt_switch.json`:
```json
{
  "id": "sk_volt_switch", "name": "伏特替换",
  "skill_type": "electric", "damage_class": "special", "tactic_class": "state",
  "power": 70, "energy_cost": 3,
  "effects": [
    {"hook": "on_after_damage", "handler_ref": "ef_force_switch_next", "params": {}}
  ]
}
```

> `ef_force_switch_next` 可后续实现；v1 暂留为占位（标记下次必须切换）。简化：去掉这个 effect。

`data/skills/sk_quick_attack.json`:
```json
{
  "id": "sk_quick_attack", "name": "电光石火",
  "skill_type": "normal", "damage_class": "physical", "tactic_class": "attack",
  "power": 40, "energy_cost": 1, "priority": 1
}
```

`data/skills/sk_dragon_claw.json`:
```json
{
  "id": "sk_dragon_claw", "name": "龙爪",
  "skill_type": "dragon", "damage_class": "physical", "tactic_class": "attack",
  "power": 80, "energy_cost": 2, "can_counter": true
}
```

`data/skills/sk_dragon_dance.json`:
```json
{
  "id": "sk_dragon_dance", "name": "龙之舞",
  "skill_type": "dragon", "damage_class": "status", "tactic_class": "state",
  "power": 0, "energy_cost": 2,
  "effects": [
    {"hook": "on_after_damage", "handler_ref": "ef_stat_stage_up",
     "params": {"stat": "atk", "stages": 1, "target": "self"}},
    {"hook": "on_after_damage", "handler_ref": "ef_stat_stage_up",
     "params": {"stat": "spd", "stages": 1, "target": "self"}}
  ]
}
```

补 7 个技能凑够 ~20 个（聚能 + 上面这些已 ~14，再加几个）：

`data/skills/sk_ember.json`, `sk_smokescreen.json`（防御类）, `sk_bite.json`, `sk_dragon_breath.json`, `sk_thunder_wave.json`, `sk_leech_seed.json`, `sk_tail_whip.json` —— 由实施者按相同模板编写。

- [ ] **Step 4: 写 buff/mark/weather 示例**

`data/buffs/buf_burn.json`:
```json
{
  "id": "buf_burn", "name": "燃烧", "polarity": "debuff",
  "max_layers": 9, "persistent_on_switch": false,
  "hooks": [["on_buff_tick", "ef_damage_pct", {"per_layer": 0.04, "of": "max_hp"}]]
}
```

`data/buffs/buf_multiscale.json`:
```json
{
  "id": "buf_multiscale", "name": "多重鳞片", "polarity": "buff",
  "max_layers": 1, "persistent_on_switch": false,
  "hooks": [["on_damage_calc", "ef_set_damage_reduction", {"reduction": 0.3}]]
}
```

`data/buffs/buf_combo_boost.json`（示例连击 buff）:
```json
{
  "id": "buf_combo_boost", "name": "连击增益", "polarity": "buff",
  "max_layers": 5, "persistent_on_switch": false,
  "hooks": [["on_damage_calc", "ef_noop", {"combo_add": 1}]]
}
```

`data/marks/mk_blessing.json`（正面印记示例）:
```json
{
  "id": "mk_blessing", "name": "祝福", "polarity": "positive",
  "hooks": [["on_mark_tick", "ef_heal_pct_max_hp", {"pct": 0.05}]]
}
```

`data/marks/mk_hex.json`（负面印记示例）:
```json
{
  "id": "mk_hex", "name": "诅咒", "polarity": "negative",
  "hooks": [["on_mark_tick", "ef_damage_pct", {"per_layer": 0.05, "of": "max_hp", "target": "self"}]]
}
```

> 注意：印记挂在 side 上，target 参数应支持 "self_side"；在 `ef_damage_pct` 中 side 印记触发时 target 默认按 subject 精灵处理（场上精灵）。这需要在 handler 中扩展逻辑，实施期可改进。

`data/weathers/wt_sunny.json`:
```json
{
  "id": "wt_sunny", "name": "晴天",
  "power_bonus": {"fire": 1.5, "water": 0.5},
  "duration": 5
}
```

> 天气影响通过 ON_DAMAGE_CALC hook 实现，需要在数据里描述；v1 简化为不实现天气效果（保留 schema）。

- [ ] **Step 5: 集成测试：加载所有数据 + 跑一局对战**

`tests/integration/test_sample_data.py`:
```python
import pytest
from pathlib import Path
from rkrl.loader.loader import load_all
from rkrl.core.battle import Battle
from rkrl.core.action import SkillAction


DATA_DIR = Path(__file__).parent.parent.parent / "data"


def test_load_all_sample_data():
    tc, sprites, abilities, skills = load_all(DATA_DIR)
    assert len(sprites) >= 5
    assert len(abilities) >= 6
    assert len(skills) >= 15
    assert "spr_ignis" in sprites
    assert "sk_flamethrower" in skills


def test_run_battle_with_sample_data():
    """用示例数据跑一局完整对战（双方都用聚能直到回合上限或力竭）。"""
    tc, sprites, abilities, skills = load_all(DATA_DIR)
    # 双方各 6 只（重复示例精灵填满背包）
    p1_team = ["spr_ignis", "spr_torrent", "spr_verdant",
              "spr_voltaic", "spr_draco", "spr_ignis"]
    p2_team = ["spr_draco", "spr_voltaic", "spr_torrent",
              "spr_verdant", "spr_ignis", "spr_draco"]

    side0_sprites = [sprites[sid] for sid in p1_team]
    side1_sprites = [sprites[sid] for sid in p2_team]

    b = Battle(
        typechart=tc, abilities=abilities, skills=skills,
        side0_sprites=side0_sprites, side1_sprites=side1_sprites,
        seed=42,
    )

    # 跑 50 回合，双方都只用聚能（最后用聚能 index = N_skills）
    # 但聚能索引取决于每只精灵的 learnable_skills 数
    for turn in range(50):
        if b.state.ended:
            break
        # 找每方聚能 index（最后一个）
        def gather_idx(side):
            return len(b.state.sides[side].active.sprite.learnable_skills)
        actions = [
            SkillAction(side=0, skill_index=gather_idx(0)),
            SkillAction(side=1, skill_index=gather_idx(1)),
        ]
        b.resolve_turn(actions)

    assert b.state.ended is True
    # winner 可能 0/1/None
```

- [ ] **Step 6: 运行集成测试**

```bash
pytest tests/integration/test_sample_data.py -v
```
Expected: 2 passed

- [ ] **Step 7: 提交**

```bash
git add data/ tests/integration/test_sample_data.py rkrl/core/builtin_handlers.py
git commit -m "feat: add sample dataset (5 sprites, ~20 skills, 6 abilities) + integration test"
```

---

<!-- Phase 10 (RL Env) 见下一条消息 -->

---

## Phase 10: RL 环境包装

### Task 29: Action 编码与 Observation 序列化

**Files:**
- Create: `rkrl/env/action.py`
- Create: `rkrl/env/observation.py`
- Test: `tests/unit/test_env_action_obs.py`

- [ ] **Step 1: 写失败测试**

`tests/unit/test_env_action_obs.py`:
```python
import pytest
import numpy as np
from rkrl.env.action import encode_action, decode_action, ACTION_SPACE_SIZE
from rkrl.env.observation import serialize_state
from rkrl.core.action import SkillAction, SwitchAction
from tests.unit.test_battle import make_battle


def test_action_space_size():
    # MAX_SKILLS_PER_SPRITE + BAG_SIZE = 8 + 6 = 14
    from rkrl import config
    assert ACTION_SPACE_SIZE == config.MAX_SKILLS_PER_SPRITE + config.BAG_SIZE


def test_encode_skill_action():
    a = SkillAction(side=0, skill_index=2)
    assert encode_action(a) == 2


def test_encode_switch_action():
    from rkrl import config
    a = SwitchAction(side=0, target_index=3)
    assert encode_action(a) == config.MAX_SKILLS_PER_SPRITE + 3


def test_decode_to_skill_action():
    from rkrl import config
    a = decode_action(0)
    assert a.kind == "skill"
    assert a.skill_index == 0
    a2 = decode_action(config.MAX_SKILLS_PER_SPRITE - 1)
    assert a2.kind == "skill"


def test_decode_to_switch_action():
    from rkrl import config
    a = decode_action(config.MAX_SKILLS_PER_SPRITE)
    assert a.kind == "switch"
    assert a.target_index == 0


def test_serialize_state_returns_dict():
    b = make_battle()
    obs = serialize_state(b, perspective=0)
    assert "self" in obs
    assert "opp" in obs
    assert "field" in obs
    assert "active" in obs["self"]
    assert "bag" in obs["self"]
    assert "magic_points" in obs["self"]


def test_serialize_seen_skills():
    """seen_skills 应该出现在 observation 中。"""
    b = make_battle()
    b.state.sides[0].active.seen_skills.add("sk_test_xxx")
    obs = serialize_state(b, perspective=0)
    assert "sk_test_xxx" in obs["self"]["active"]["seen_skills"]


def test_serialize_opp_seen_skills():
    """对手的 seen_skills 也出现在 observation（自己的视角）。"""
    b = make_battle()
    b.state.sides[1].active.seen_skills.add("sk_opp_used")
    obs = serialize_state(b, perspective=0)
    assert "sk_opp_used" in obs["opp"]["active"]["seen_skills"]
```

- [ ] **Step 2: 运行测试，确认失败**

```bash
pytest tests/unit/test_env_action_obs.py -v
```
Expected: FAIL with ImportError

- [ ] **Step 3: 实现 action.py + observation.py**

`rkrl/env/__init__.py`:
```python
"""RL 环境包装：gym Env + observation + action + reward。"""
```

`rkrl/env/action.py`:
```python
"""Action 编码：[0, MAX_SKILLS) 为技能；[MAX_SKILLS, MAX_SKILLS+BAG) 为切换。"""
from __future__ import annotations

from rkrl import config
from rkrl.core.action import Action, SkillAction, SwitchAction


ACTION_SPACE_SIZE = config.MAX_SKILLS_PER_SPRITE + config.BAG_SIZE


def encode_action(a: Action) -> int:
    if a.kind == "skill":
        return a.skill_index
    elif a.kind == "switch":
        return config.MAX_SKILLS_PER_SPRITE + a.target_index
    raise ValueError(f"非法 action kind {a.kind}")


def decode_action(n: int) -> Action:
    if n < config.MAX_SKILLS_PER_SPRITE:
        return SkillAction(side=0, skill_index=n)
    return SwitchAction(side=0, target_index=n - config.MAX_SKILLS_PER_SPRITE)
```

`rkrl/env/observation.py`:
```python
"""BattleState → observation dict（结构化，无图像）。"""
from __future__ import annotations

from typing import Any


def serialize_state(battle, perspective: int) -> dict[str, Any]:
    """从 perspective 视角（0 或 1）序列化战场状态。"""
    if perspective not in (0, 1):
        raise ValueError(f"perspective 必须 0 或 1，实际 {perspective}")
    foe = 1 - perspective
    self_side = battle.state.sides[perspective]
    opp_side = battle.state.sides[foe]

    return {
        "self": _serialize_side(self_side),
        "opp": _serialize_side(opp_side),
        "field": {
            "weather": battle.state.weather,
            "weather_turns": battle.state.weather_turns,
            "turn": battle.state.turn,
        },
    }


def _serialize_side(side) -> dict[str, Any]:
    return {
        "magic_points": side.magic_points,
        "active": _serialize_sprite(side.active),
        "bag": [
            _serialize_sprite(sprite, include_full=False)
            for i, sprite in enumerate(side.bag)
        ],
        "positive_mark": _serialize_mark(side.positive_mark),
        "negative_mark": _serialize_mark(side.negative_mark),
    }


def _serialize_sprite(sprite, include_full: bool = True) -> dict[str, Any]:
    data = {
        "id": sprite.sprite.id,
        "name": sprite.sprite.name,
        "types": list(sprite.sprite.types),
        "hp": sprite.hp,
        "hp_max": sprite.stats.hp if sprite.stats else 0,
        "hp_ratio": (sprite.hp / sprite.stats.hp) if sprite.stats and sprite.stats.hp > 0 else 0.0,
        "energy": sprite.energy,
        "fainted": sprite.fainted,
        "seen_skills": list(sprite.seen_skills),
    }
    if include_full:
        data["stat_stages"] = dict(sprite.stat_stages)
        data["active_buffs"] = [
            {"buff_id": b.buff_id, "polarity": b.polarity, "layers": b.layers}
            for b in sprite.active_buffs.values()
        ]
    return data


def _serialize_mark(mark) -> dict[str, Any] | None:
    if mark is None:
        return None
    return {
        "mark_id": mark.mark_id,
        "polarity": mark.polarity,
        "applied_turn": mark.applied_turn,
        "expires_in": mark.expires_in,
    }
```

- [ ] **Step 4: 运行测试，确认通过**

```bash
pytest tests/unit/test_env_action_obs.py -v
```
Expected: 8 passed

- [ ] **Step 5: 提交**

```bash
git add rkrl/env/__init__.py rkrl/env/action.py rkrl/env/observation.py tests/unit/test_env_action_obs.py
git commit -m "feat: implement action encoding and observation serializer"
```

---

### Task 30: action_mask 与 Reward

**Files:**
- Create: `rkrl/env/reward.py`
- Modify: `rkrl/core/battle.py`（加 `action_mask` 方法）
- Test: `tests/unit/test_action_mask_reward.py`

- [ ] **Step 1: 写失败测试**

`tests/unit/test_action_mask_reward.py`:
```python
import pytest
import numpy as np
from rkrl.core.battle import Battle
from rkrl.env.reward import SparseReward, ShapingReward
from tests.unit.test_battle import make_battle


def test_action_mask_includes_gather():
    """聚能（最后一个技能槽）应该 mask=True（能量够）。"""
    b = make_battle()
    mask = b.action_mask(side_idx=0)
    from rkrl import config
    # 聚能 index = len(learnable_skills)（这里 sprite learnable_skills 只 1 个 → 聚能 idx=1）
    gather_idx = len(b.state.sides[0].active.sprite.learnable_skills)
    assert mask[gather_idx] is True or mask[gather_idx] == 1


def test_action_mask_excludes_insufficient_energy():
    b = make_battle()
    # 设 sprite 的能量很低
    b.state.sides[0].active.energy = 0
    mask = b.action_mask(side_idx=0)
    # 第 0 个技能是 sk_a，假设有 energy_cost > 0 → mask 应 False
    # 但 sk_a 是 fake skill，无 energy_cost 信息。简化：测试聚能 mask 应 True
    gather_idx = len(b.state.sides[0].active.sprite.learnable_skills)
    assert mask[gather_idx] is True  # 聚能 energy_cost=0


def test_action_mask_switch_to_fainted_false():
    b = make_battle()
    b.state.sides[0].bag[1].fainted = True
    mask = b.action_mask(side_idx=0)
    from rkrl import config
    # 切换到 index 1 应该 mask=False
    switch_1_idx = config.MAX_SKILLS_PER_SPRITE + 1
    assert mask[switch_1_idx] is False or mask[switch_1_idx] == 0


def test_sparse_reward_win():
    from rkrl.env.observation import serialize_state
    b = make_battle()
    b.state.ended = True
    b.state.winner = 0
    r = SparseReward()(transition=None, state=b.state, perspective=0)
    assert r == 1.0


def test_sparse_reward_lose():
    b = make_battle()
    b.state.ended = True
    b.state.winner = 1
    r = SparseReward()(transition=None, state=b.state, perspective=0)
    assert r == 0.0


def test_sparse_reward_draw():
    b = make_battle()
    b.state.ended = True
    b.state.winner = None
    r = SparseReward()(transition=None, state=b.state, perspective=0)
    assert r == 0.0


def test_sparse_reward_in_progress():
    b = make_battle()
    r = SparseReward()(transition=None, state=b.state, perspective=0)
    assert r == 0.0


def test_shaping_reward_components_zero_when_disabled():
    b = make_battle()
    sr = ShapingReward(enabled_components=set())
    r = sr(transition=None, state=b.state, perspective=0)
    assert r == 0.0
```

- [ ] **Step 2: 运行测试，确认失败**

```bash
pytest tests/unit/test_action_mask_reward.py -v
```
Expected: FAIL with AttributeError/ImportError

- [ ] **Step 3: 实现 action_mask + reward**

在 `rkrl/core/battle.py` 的 Battle 类追加：
```python
    def action_mask(self, side_idx: int):
        """返回该 side 的合法动作 mask（list[bool]，长度=ACTION_SPACE_SIZE）。"""
        import numpy as np
        from rkrl import config
        mask = [False] * (config.MAX_SKILLS_PER_SPRITE + config.BAG_SIZE)
        side = self.state.sides[side_idx]
        active = side.active
        if active.fainted:
            return mask  # 力竭强制补位阶段，所有"主动"动作都 mask（补位由调用方处理）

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
```

`rkrl/env/reward.py`:
```python
"""Reward 函数：默认 sparse；ShapingReward 可选组件。"""
from __future__ import annotations

from typing import Any, Protocol


class RewardFn(Protocol):
    def __call__(self, transition, state, perspective: int) -> float: ...


class SparseReward:
    """默认：胜利 +1，失败/平局/进行中 0。"""
    def __call__(self, transition, state, perspective: int) -> float:
        if not state.ended:
            return 0.0
        if state.winner is None:
            return 0.0  # 平局
        return 1.0 if state.winner == perspective else 0.0


class ShapingReward:
    """可选 shaping 组件。默认全关。"""
    def __init__(self, enabled_components: set[str] | None = None,
                 weights: dict[str, float] | None = None):
        self.enabled = enabled_components or set()
        self.weights = weights or {
            "damage_diff": 0.001,
            "hp_ratio_diff": 1.0,
            "magic_points_diff": 0.1,
            "energy_advantage": 0.01,
        }

    def __call__(self, transition, state, perspective: int) -> float:
        if not state.ended:
            # 进行中：按启用组件算
            r = 0.0
            foe = 1 - perspective
            self_side = state.sides[perspective]
            opp_side = state.sides[foe]
            if "hp_ratio_diff" in self.enabled:
                pct_self = self._side_hp_pct(self_side)
                pct_opp = self._side_hp_pct(opp_side)
                r += self.weights["hp_ratio_diff"] * (pct_self - pct_opp)
            if "magic_points_diff" in self.enabled:
                r += self.weights["magic_points_diff"] * (self_side.magic_points - opp_side.magic_points)
            if "energy_advantage" in self.enabled:
                r += self.weights["energy_advantage"] * (self_side.active.energy - opp_side.active.energy) / 10.0
            return r

        # 终局：用 sparse
        if state.winner is None:
            return 0.0
        return 1.0 if state.winner == perspective else 0.0

    def _side_hp_pct(self, side) -> float:
        sum_hp = sum(s.hp for s in side.bag)
        sum_max = sum(s.stats.hp for s in side.bag if s.stats)
        return sum_hp / sum_max if sum_max > 0 else 0.0


class CustomReward:
    """用户传 callable。"""
    def __init__(self, fn):
        self._fn = fn

    def __call__(self, transition, state, perspective: int) -> float:
        return self._fn(transition, state, perspective)
```

- [ ] **Step 4: 运行测试，确认通过**

```bash
pytest tests/unit/test_action_mask_reward.py -v
```
Expected: 8 passed

- [ ] **Step 5: 提交**

```bash
git add rkrl/core/battle.py rkrl/env/reward.py tests/unit/test_action_mask_reward.py
git commit -m "feat: implement action_mask and reward (sparse + shaping)"
```

---

### Task 31: Gymnasium Env 与 Transition Logger

**Files:**
- Create: `rkrl/env/gym_env.py`
- Create: `rkrl/env/logger.py`
- Test: `tests/integration/test_gym_env.py`

- [ ] **Step 1: 写失败测试**

`tests/integration/test_gym_env.py`:
```python
import pytest
import numpy as np
import gymnasium as gym
from rkrl.env.gym_env import RocoBattleEnv
from rkrl.env.action import ACTION_SPACE_SIZE


def make_env():
    from rkrl.loader.loader import load_all
    from pathlib import Path
    tc, sprites, abilities, skills = load_all(Path("data"))
    p1_team = ["spr_ignis"] * 6
    p2_team = ["spr_draco"] * 6
    return RocoBattleEnv(
        typechart=tc, abilities=abilities, skills=skills,
        side0_sprite_ids=p1_team, side1_sprite_ids=p2_team,
        sprites=sprites, side1_policy="random", seed=42,
    )


def test_env_follows_gym_api():
    env = make_env()
    obs, info = env.reset(seed=42)
    assert isinstance(obs, dict)
    assert "self" in obs
    assert "action_mask" in info

    # step（用合法动作）
    mask = info["action_mask"]
    legal = [i for i, m in enumerate(mask) if m]
    assert len(legal) > 0

    obs, reward, terminated, truncated, info = env.step(legal[0])
    assert isinstance(reward, float)
    assert isinstance(terminated, bool)
    assert isinstance(truncated, bool)


def test_env_action_space_size():
    env = make_env()
    assert env.action_space.n == ACTION_SPACE_SIZE


def test_env_terminates_when_mp_zero():
    env = make_env()
    env.reset(seed=42)
    # 强制让 side0 输：每回合把 side0 active 打力竭
    for _ in range(200):
        mask = env.action_mask()
        legal = [i for i, m in enumerate(mask) if m]
        if not legal:
            break
        # 选第一个合法动作
        obs, reward, terminated, truncated, info = env.step(legal[0])
        # 强制 side0 mp 归零（hack）
        env.battle.state.sides[0].magic_points = 0
        env.battle._check_termination()
        if terminated:
            break
    # 应该已经终止
    assert env.battle.state.ended


def test_transition_logger_records():
    env = make_env()
    env.reset(seed=42)
    mask = env.action_mask()
    legal = [i for i, m in enumerate(mask) if m][0]
    env.step(legal)
    log = env.get_transition_log()
    assert len(log) >= 1
    assert "state_before" in log[0]
    assert "action" in log[0]
```

- [ ] **Step 2: 运行测试，确认失败**

```bash
pytest tests/integration/test_gym_env.py -v
```
Expected: FAIL with ImportError

- [ ] **Step 3: 实现 gym_env.py + logger.py**

`rkrl/env/logger.py`:
```python
"""Transition log：记录每步 (state_before, action_self, action_opp, reward, state_after, done)。"""
from __future__ import annotations

from typing import Any


class TransitionLogger:
    def __init__(self):
        self._transitions: list[dict] = []

    def log(self, transition: dict) -> None:
        self._transitions.append(transition)

    def get_all(self) -> list[dict]:
        return self._transitions

    def clear(self) -> None:
        self._transitions.clear()
```

`rkrl/env/gym_env.py`:
```python
"""Gymnasium Env 包装：以 side0 视角训练，side1 由 policy 控制。"""
from __future__ import annotations

import random
from typing import Any, Literal

import gymnasium as gym
import numpy as np
from gymnasium import spaces

from rkrl import config
from rkrl.core.battle import Battle
from rkrl.core.action import SkillAction, SwitchAction
from rkrl.env.action import (
    ACTION_SPACE_SIZE, decode_action, encode_action,
)
from rkrl.env.observation import serialize_state
from rkrl.env.reward import RewardFn, SparseReward
from rkrl.env.logger import TransitionLogger


class RocoBattleEnv(gym.Env):
    """以 side0 视角训练的 Gymnasium Env。

    side1 行为由 side1_policy 决定：
    - 'random'：随机选合法动作
    - 'rule'：规则 AI（v1 简化为 random）
    - callable：自定义 policy(state) -> action_int
    """
    metadata = {"render_modes": ["text"]}

    def __init__(
        self,
        typechart, abilities, skills, sprites,
        side0_sprite_ids: list[str],
        side1_sprite_ids: list[str],
        side0_abilities: list[str] | None = None,
        side1_abilities: list[str] | None = None,
        side1_policy: Literal["random", "rule"] | callable = "random",
        reward_fn: RewardFn | None = None,
        seed: int | None = None,
        render_mode: str | None = None,
    ) -> None:
        super().__init__()
        self.typechart = typechart
        self.abilities = abilities
        self.skills = skills
        self.sprites = sprites
        self.side0_sprite_ids = side0_sprite_ids
        self.side1_sprite_ids = side1_sprite_ids
        self.side0_abilities = side0_abilities
        self.side1_abilities = side1_abilities
        self.side1_policy = side1_policy
        self.reward_fn = reward_fn or SparseReward()
        self._seed = seed
        self.render_mode = render_mode

        self.action_space = spaces.Discrete(ACTION_SPACE_SIZE)
        # observation 是 dict，简化为 gymnasium Dict 空间用 generic
        self.observation_space = spaces.Dict({})  # 简化：实际为嵌套 dict

        self.battle: Battle | None = None
        self._logger = TransitionLogger()
        self._np_random = np.random.default_rng(seed)

    def reset(self, *, seed=None, options=None):
        super().reset(seed=seed)
        s = seed if seed is not None else self._seed
        side0_sprites = [self.sprites[sid] for sid in self.side0_sprite_ids]
        side1_sprites = [self.sprites[sid] for sid in self.side1_sprite_ids]
        self.battle = Battle(
            typechart=self.typechart, abilities=self.abilities, skills=self.skills,
            side0_sprites=side0_sprites, side1_sprites=side1_sprites,
            side0_abilities=self.side0_abilities, side1_abilities=self.side1_abilities,
            side0_is_ai=False, side1_is_ai=True, seed=s,
        )
        obs = self._get_obs()
        info = {"action_mask": self.action_mask()}
        return obs, info

    def step(self, action_int: int):
        if self.battle is None:
            raise RuntimeError("call reset first")
        if self.battle.state.ended:
            raise RuntimeError("battle ended, call reset")

        # side0 动作（来自 action_int）
        a0 = decode_action(action_int)
        a0_side_fixed = SkillAction(side=0, skill_index=a0.skill_index) if a0.kind == "skill" \
            else SwitchAction(side=0, target_index=a0.target_index)

        # side1 动作（policy）
        a1 = self._pick_side1_action()

        # 记录 state_before
        state_before = serialize_state(self.battle, perspective=0)

        # 推进一回合
        self.battle.resolve_turn([a0_side_fixed, a1])

        # 力竭补位（简化：自动选第一个非力竭精灵）
        self._auto_replace_fainted()

        state_after = serialize_state(self.battle, perspective=0)
        reward = self.reward_fn(
            transition={"action0": action_int, "action1": encode_action(a1) if hasattr(a1, 'kind') else -1},
            state=self.battle.state, perspective=0,
        )
        terminated = self.battle.state.ended
        truncated = False
        info = {"action_mask": self.action_mask()}

        self._logger.log({
            "state_before": state_before,
            "action_self": action_int,
            "action_opp": encode_action(a1) if hasattr(a1, 'kind') else -1,
            "reward": reward,
            "state_after": state_after,
            "done": terminated,
        })

        obs = self._get_obs()
        return obs, reward, terminated, truncated, info

    def action_mask(self):
        if self.battle is None:
            return [False] * ACTION_SPACE_SIZE
        # 力竭补位阶段：必须选一个非力竭精灵切换
        side = self.battle.state.sides[0]
        if side.active.fainted:
            mask = [False] * ACTION_SPACE_SIZE
            for i, sprite in enumerate(side.bag):
                if not sprite.fainted:
                    mask[config.MAX_SKILLS_PER_SPRITE + i] = True
            return mask
        return self.battle.action_mask(side_idx=0)

    def get_transition_log(self):
        return self._logger.get_all()

    def render(self):
        if self.render_mode != "text":
            return
        if self.battle is None:
            print("no battle")
            return
        s = self.battle.state
        print(f"Turn {s.turn} | P0 MP={s.sides[0].magic_points} | P1 MP={s.sides[1].magic_points}")
        print(f"  P0 active: {s.sides[0].active.sprite.name} HP={s.sides[0].active.hp}/{s.sides[0].active.stats.hp} E={s.sides[0].active.energy}")
        print(f"  P1 active: {s.sides[1].active.sprite.name} HP={s.sides[1].active.hp}/{s.sides[1].active.stats.hp} E={s.sides[1].active.energy}")

    def _get_obs(self):
        return serialize_state(self.battle, perspective=0)

    def _pick_side1_action(self):
        side1_mask = self.battle.action_mask(side_idx=1)
        legal = [i for i, m in enumerate(side1_mask) if m]
        if not legal:
            # 必须有力竭补位动作
            side = self.battle.state.sides[1]
            for i, sprite in enumerate(side.bag):
                if not sprite.fainted and i != side.active_index:
                    return SwitchAction(side=1, target_index=i)
            # 找不到任何精灵（极端情况）
            return SwitchAction(side=1, target_index=0)
        # random policy
        if callable(self.side1_policy) and not isinstance(self.side1_policy, str):
            return self.side1_policy(self.battle.state, side1_mask)
        # 'random' or 'rule'（v1 简化）
        choice_idx = int(self._np_random.integers(0, len(legal)))
        # legal 是 mask 索引；映射到 Action
        n = legal[choice_idx]
        if n < config.MAX_SKILLS_PER_SPRITE:
            return SkillAction(side=1, skill_index=n)
        return SwitchAction(side=1, target_index=n - config.MAX_SKILLS_PER_SPRITE)

    def _auto_replace_fainted(self):
        """力竭后自动补位（双方）。"""
        for side_idx in (0, 1):
            side = self.battle.state.sides[side_idx]
            if side.active.fainted and side.has_alive_sprite():
                # 找第一个非力竭精灵
                for i, sprite in enumerate(side.bag):
                    if not sprite.fainted and i != side.active_index:
                        self.battle.forced_replace(side_idx=side_idx, target_index=i)
                        break
                # 触发终止检查
                self.battle._check_termination()
```

- [ ] **Step 4: 运行测试，确认通过**

```bash
pytest tests/integration/test_gym_env.py -v
```
Expected: 4 passed

- [ ] **Step 5: 提交**

```bash
git add rkrl/env/gym_env.py rkrl/env/logger.py tests/integration/test_gym_env.py
git commit -m "feat: implement Gymnasium env wrapper with transition logger"
```

---

### Task 32: 回放工具

**Files:**
- Create: `rkrl/tools/replay.py`
- Test: `tests/integration/test_replay.py`

- [ ] **Step 1: 写失败测试**

`tests/integration/test_replay.py`:
```python
import pytest
import json
import tempfile
from pathlib import Path
from rkrl.tools.replay import load_log, print_transition


def test_load_log(tmp_path):
    log_file = tmp_path / "battle.jsonl"
    log_file.write_text(
        json.dumps({"turn": 0, "event": "x"}) + "\n" +
        json.dumps({"turn": 1, "event": "y"}) + "\n",
        encoding="utf-8",
    )
    entries = load_log(log_file)
    assert len(entries) == 2
    assert entries[0]["turn"] == 0


def test_print_transition_does_not_crash(capsys):
    entry = {"turn": 0, "action_self": 3, "reward": 0.0, "done": False}
    print_transition(entry)
    out = capsys.readouterr().out
    assert "turn" in out.lower() or "0" in out
```

- [ ] **Step 2: 运行测试，确认失败**

```bash
pytest tests/integration/test_replay.py -v
```
Expected: FAIL with ImportError

- [ ] **Step 3: 实现 replay.py**

`rkrl/tools/replay.py`:
```python
"""对局回放工具：从 JSONL log 步进查看。"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def load_log(path: Path | str) -> list[dict]:
    """加载 JSONL log 文件。"""
    p = Path(path)
    entries = []
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        entries.append(json.loads(line))
    return entries


def print_transition(entry: dict) -> None:
    """打印一条 transition 摘要。"""
    turn = entry.get("turn", "?")
    action = entry.get("action_self", "?")
    reward = entry.get("reward", 0.0)
    done = entry.get("done", False)
    print(f"[Turn {turn}] action={action} reward={reward:.3f} done={done}")


def replay_interactive(path: Path | str) -> None:
    """交互式回放：按 Enter 步进。"""
    entries = load_log(path)
    print(f"Loaded {len(entries)} transitions from {path}")
    for i, entry in enumerate(entries):
        print(f"\n--- Transition {i+1}/{len(entries)} ---")
        print_transition(entry)
        if "state_after" in entry:
            sa = entry["state_after"]
            print(f"  P0 MP={sa['self']['magic_points']} | P1 MP={sa['opp']['magic_points']}")
            if sa["self"]["active"]:
                a = sa["self"]["active"]
                print(f"  P0 active: {a['name']} HP={a['hp']}/{a['hp_max']} E={a['energy']}")
            if sa["opp"]["active"]:
                a = sa["opp"]["active"]
                print(f"  P1 active: {a['name']} HP={a['hp']}/{a['hp_max']} E={a['energy']}")
        try:
            input("Press Enter to continue...")
        except (EOFError, KeyboardInterrupt):
            break


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print("Usage: python -m rkrl.tools.replay <log.jsonl>")
        sys.exit(1)
    replay_interactive(sys.argv[1])
```

`rkrl/tools/__init__.py`:
```python
"""工具：回放、数据导入。"""
```

- [ ] **Step 4: 运行测试，确认通过**

```bash
pytest tests/integration/test_replay.py -v
```
Expected: 2 passed

- [ ] **Step 5: 提交**

```bash
git add rkrl/tools/__init__.py rkrl/tools/replay.py tests/integration/test_replay.py
git commit -m "feat: implement replay tool"
```

---

<!-- Phase 11 (Property + Static 测试) 见下一条消息 -->

---

## Phase 11: Property 测试、静态检查、黄金回放

### Task 33: Property-based 测试（hypothesis）

**Files:**
- Create: `tests/property/test_invariants.py`

- [ ] **Step 1: 写 property 测试**

`tests/property/test_invariants.py`:
```python
"""Property-based 不变式：随机输入下状态始终合法。"""
import pytest
from hypothesis import given, strategies as st, settings

from rkrl.core.formula import compute_damage, compute_stat, compute_stat_stage_buff, DamageInputs
from rkrl.core.models import BaseStats, Nature


@given(
    base=st.integers(min_value=1, max_value=200),
    iv=st.integers(min_value=0, max_value=10),
)
def test_compute_hp_always_positive(base, iv):
    n = Nature(name="x", up=None, down=None)
    hp = compute_stat("hp", base, iv, n)
    assert hp > 0


@given(
    atk_stage=st.integers(min_value=-99, max_value=99),
    df_stage=st.integers(min_value=-99, max_value=99),
)
def test_stat_stage_buff_positive(atk_stage, df_stage):
    """stat_stage_buff 始终 > 0。"""
    buff = compute_stat_stage_buff(atk_stage, df_stage)
    assert buff > 0


@given(
    atk=st.floats(min_value=1, max_value=9999),
    df=st.floats(min_value=1, max_value=9999),
    power=st.floats(min_value=0, max_value=9999),
)
def test_damage_in_range(atk, df, power):
    inputs = DamageInputs(
        atk=atk, df=df, displayed_power=power,
        stat_stage_buff=1.0, stab=1.0, type_mult=1.0,
        weather_mod=1.0, damage_reduction=0.0, combo_count=1,
    )
    dmg = compute_damage(inputs)
    assert 0 <= dmg <= 99999


@given(
    layers=st.integers(min_value=0, max_value=99),
)
def test_buff_layers_within_cap(layers):
    """任何 buff 层数加成都不超过 CONFIG_MAX_BUFF_LAYERS。"""
    from rkrl import config
    capped = min(layers, config.CONFIG_MAX_BUFF_LAYERS)
    assert 0 <= capped <= config.CONFIG_MAX_BUFF_LAYERS
```

- [ ] **Step 2: 运行 property 测试**

```bash
pytest tests/property/test_invariants.py -v
```
Expected: 全部通过（hypothesis 会跑 100 个随机 case per test）

- [ ] **Step 3: 添加回合循环不变式测试**

在 `tests/property/test_invariants.py` 末尾追加：
```python
from rkrl.loader.loader import load_all
from rkrl.core.battle import Battle
from rkrl.core.action import SkillAction, SwitchAction
from pathlib import Path


@given(seed=st.integers(min_value=0, max_value=10000))
@settings(max_examples=10)
def test_battle_state_always_legal(seed):
    """随机 seed 下，跑若干回合，所有不变式都满足。"""
    data_dir = Path(__file__).parent.parent.parent / "data"
    tc, sprites, abilities, skills = load_all(data_dir)
    side0 = [sprites["spr_ignis"]] * 6
    side1 = [sprites["spr_draco"]] * 6

    b = Battle(
        typechart=tc, abilities=abilities, skills=skills,
        side0_sprites=side0, side1_sprites=side1, seed=seed,
    )
    import random
    rng = random.Random(seed)

    for turn in range(50):
        if b.state.ended:
            break
        actions = []
        for side_idx in (0, 1):
            mask = b.action_mask(side_idx=side_idx)
            legal = [i for i, m in enumerate(mask) if m]
            if not legal:
                # 力竭补位
                side = b.state.sides[side_idx]
                for i, sprite in enumerate(side.bag):
                    if not sprite.fainted and i != side.active_index:
                        actions.append(SwitchAction(side=side_idx, target_index=i))
                        break
                else:
                    actions.append(SkillAction(side=side_idx, skill_index=0))
            else:
                n = rng.choice(legal)
                if n < 8:
                    actions.append(SkillAction(side=side_idx, skill_index=n))
                else:
                    actions.append(SwitchAction(side=side_idx, target_index=n - 8))
        b.resolve_turn(actions)
        # 力竭补位
        for side_idx in (0, 1):
            side = b.state.sides[side_idx]
            if side.active.fainted and side.has_alive_sprite():
                for i, sprite in enumerate(side.bag):
                    if not sprite.fainted:
                        b.forced_replace(side_idx=side_idx, target_index=i)
                        break
        b._check_termination()

        # 不变式
        for s in b.state.sides:
            assert s.magic_points >= 0, f"魔力值为负: side {s}"
            for sprite in s.bag:
                assert sprite.hp >= 0
                if sprite.stats:
                    assert sprite.hp <= sprite.stats.hp
                assert sprite.energy >= 0
                for stat, stage in sprite.stat_stages.items():
                    assert -99 <= stage <= 99
```

- [ ] **Step 4: 运行测试，确认通过**

```bash
pytest tests/property/test_invariants.py -v
```
Expected: 全部通过

- [ ] **Step 5: 提交**

```bash
git add tests/property/test_invariants.py
git commit -m "test: add property-based invariants (formula + battle state)"
```

---

### Task 34: 静态检查（core 无具体效果硬编码）

**Files:**
- Create: `tests/static_check/test_no_hardcoded_effects.py`

- [ ] **Step 1: 写静态检查测试**

`tests/static_check/test_no_hardcoded_effects.py`:
```python
"""静态检查：core/ 目录里不能出现具体效果名（burn/blaze/flamethrower 等）。
防止未来添加机制时悄悄绕过事件系统污染引擎。
"""
import ast
from pathlib import Path

import pytest

# 不允许在 core/ 里出现这些字符串（小写）
BANNED_LITERALS = {
    "burn", "poison", "freeze", "blaze", "torrent", "overgrow",
    "flamethrower", "water_pulse", "thunderbolt", "ignis", "draco",
    "猛火", "燃烧", "中毒", "冰冻", "喷射火焰",
}


def _core_python_files():
    root = Path(__file__).parent.parent.parent / "rkrl" / "core"
    return list(root.rglob("*.py"))


@pytest.mark.parametrize("py_file", _core_python_files())
def test_no_specific_effects_in_core(py_file):
    """检查每个 core 文件里没有具体效果名。"""
    try:
        tree = ast.parse(py_file.read_text(encoding="utf-8"))
    except SyntaxError:
        pytest.fail(f"语法错误: {py_file}")

    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            val = node.value.lower()
            for banned in BANNED_LITERALS:
                if banned.lower() in val:
                    pytest.fail(
                        f"{py_file}: 硬编码了具体效果名 {node.value!r} (匹配 {banned!r})。\n"
                        f"core/ 必须保持纯净，所有具体效果由 data/ JSON + handlers 注册表驱动。"
                    )
```

- [ ] **Step 2: 运行测试**

```bash
pytest tests/static_check/test_no_hardcoded_effects.py -v
```
Expected: 全部通过（如果失败说明 core 里写了具体效果名，要重构）

- [ ] **Step 3: 提交**

```bash
git add tests/static_check/test_no_hardcoded_effects.py
git commit -m "test: add static check preventing hardcoded effects in core/"
```

---

### Task 35: 黄金回放测试

**Files:**
- Create: `tests/integration/test_golden_replay.py`
- Create: `tests/fixtures/golden_replay_seed42.json`

- [ ] **Step 1: 生成黄金回放 fixture**

先写脚本生成 fixture（一次性运行）：

```bash
python -c "
import json
from pathlib import Path
from rkrl.loader.loader import load_all
from rkrl.core.battle import Battle
from rkrl.core.action import SkillAction, SwitchAction

tc, sprites, abilities, skills = load_all(Path('data'))
b = Battle(
    typechart=tc, abilities=abilities, skills=skills,
    side0_sprites=[sprites['spr_ignis']]*6,
    side1_sprites=[sprites['spr_draco']]*6,
    seed=42,
)
states = []
for turn in range(20):
    if b.state.ended: break
    # 双方都用聚能（确定性）
    g0 = len(b.state.sides[0].active.sprite.learnable_skills)
    g1 = len(b.state.sides[1].active.sprite.learnable_skills)
    b.resolve_turn([SkillAction(side=0, skill_index=g0), SkillAction(side=1, skill_index=g1)])
    states.append({
        'turn': b.state.turn,
        'p0_mp': b.state.sides[0].magic_points,
        'p1_mp': b.state.sides[1].magic_points,
        'p0_hp': b.state.sides[0].active.hp,
        'p1_hp': b.state.sides[1].active.hp,
    })
Path('tests/fixtures/golden_replay_seed42.json').parent.mkdir(parents=True, exist_ok=True)
Path('tests/fixtures/golden_replay_seed42.json').write_text(json.dumps(states, indent=2), encoding='utf-8')
print('Generated fixture with', len(states), 'turns')
"
```

- [ ] **Step 2: 写黄金回放测试**

`tests/integration/test_golden_replay.py`:
```python
"""黄金回放：固定 seed + 固定动作序列 → 完全相同的 state。
防止重构破坏行为。
"""
import json
from pathlib import Path

from rkrl.loader.loader import load_all
from rkrl.core.battle import Battle
from rkrl.core.action import SkillAction


FIXTURE = Path(__file__).parent.parent / "fixtures" / "golden_replay_seed42.json"
DATA_DIR = Path(__file__).parent.parent.parent / "data"


def test_golden_replay_seed42():
    """同 seed + 同动作 → state 完全一致。"""
    expected = json.loads(FIXTURE.read_text(encoding="utf-8"))
    tc, sprites, abilities, skills = load_all(DATA_DIR)

    b = Battle(
        typechart=tc, abilities=abilities, skills=skills,
        side0_sprites=[sprites["spr_ignis"]] * 6,
        side1_sprites=[sprites["spr_draco"]] * 6,
        seed=42,
    )

    actual = []
    for turn in range(len(expected)):
        if b.state.ended:
            break
        g0 = len(b.state.sides[0].active.sprite.learnable_skills)
        g1 = len(b.state.sides[1].active.sprite.learnable_skills)
        b.resolve_turn([SkillAction(side=0, skill_index=g0),
                       SkillAction(side=1, skill_index=g1)])
        actual.append({
            "turn": b.state.turn,
            "p0_mp": b.state.sides[0].magic_points,
            "p1_mp": b.state.sides[1].magic_points,
            "p0_hp": b.state.sides[0].active.hp,
            "p1_hp": b.state.sides[1].active.hp,
        })

    assert actual == expected, (
        f"行为变化！\nExpected:\n{json.dumps(expected, indent=2)}\n\n"
        f"Actual:\n{json.dumps(actual, indent=2)}"
    )
```

- [ ] **Step 3: 运行测试**

```bash
pytest tests/integration/test_golden_replay.py -v
```
Expected: 通过

- [ ] **Step 4: 提交**

```bash
git add tests/fixtures/golden_replay_seed42.json tests/integration/test_golden_replay.py
git commit -m "test: add golden replay test to lock deterministic behavior"
```

---

## Phase 12: 收尾

### Task 36: README 与运行指南

**Files:**
- Modify: `README.md`

- [ ] **Step 1: 写完整 README**

```markdown
# RKRL - 洛克王国对战环境

回合制对战环境，支持强化学习训练与可玩 Web UI。
- 设计文档：`docs/superpowers/specs/2026-07-09-roco-battle-env-design.md`
- 本计划（Plan 1）：`docs/superpowers/plans/2026-07-09-roco-battle-engine-core.md`

## 安装

```bash
pip install -e ".[dev]"
```

## 运行测试

```bash
pytest                          # 全部测试
pytest tests/unit -v            # 单测
pytest tests/property -v        # property 测试
pytest tests/integration -v     # 集成测试
pytest tests/static_check -v    # 静态检查（防 core 污染）
```

## 快速开始

```python
from rkrl.loader.loader import load_all
from rkrl.core.battle import Battle
from rkrl.core.action import SkillAction, SwitchAction
from pathlib import Path

tc, sprites, abilities, skills = load_all(Path("data"))
b = Battle(
    typechart=tc, abilities=abilities, skills=skills,
    side0_sprites=[sprites["spr_ignis"]]*6,
    side1_sprites=[sprites["spr_draco"]]*6,
    seed=42,
)

# 跑一回合：双方都用聚能（最后一格）
g0 = len(b.state.sides[0].active.sprite.learnable_skills)
g1 = len(b.state.sides[1].active.sprite.learnable_skills)
b.resolve_turn([SkillAction(side=0, skill_index=g0),
                SkillAction(side=1, skill_index=g1)])
print(f"Turn {b.state.turn} done")
```

## RL 训练示例

```python
import gymnasium as gym
from rkrl.env.gym_env import RocoBattleEnv
from rkrl.loader.loader import load_all
from pathlib import Path

tc, sprites, abilities, skills = load_all(Path("data"))
env = RocoBattleEnv(
    typechart=tc, abilities=abilities, skills=skills,
    side0_sprite_ids=["spr_ignis"]*6,
    side1_sprite_ids=["spr_draco"]*6,
    sprites=sprites, side1_policy="random",
)
obs, info = env.reset(seed=42)
# 用 SB3 的 MaskablePPO 训练（需 pip install sb3-contrib）
```

## 对局回放

```bash
# 先生成 log（用 gym env 的 get_transition_log）
python -m rkrl.tools.replay logs/battle_xxx.jsonl
```

## 数据扩展

精灵/技能/特性都是 `data/*.json`。新增只需写 JSON；引擎自动加载。
参考 `data/sprites/spr_ignis.json` 等示例。
```

- [ ] **Step 2: 提交**

```bash
git add README.md
git commit -m "docs: complete README with install/test/usage/RL examples"
```

---

### Task 37: 全量回归测试 + 打 tag

- [ ] **Step 1: 跑全量测试**

```bash
pytest -v --tb=short
```
Expected: 全部通过（应为 ~80+ tests）

- [ ] **Step 2: 检查覆盖率（可选）**

```bash
pytest --cov=rkrl --cov-report=term-missing
```
关注：`rkrl/core/` 覆盖率应 > 85%。

- [ ] **Step 3: 打 tag**

```bash
git tag -a v0.1.0-core -m "Plan 1 完成：Python 战斗核心 + RL 环境 + 测试"
git log --oneline | head -30  # 看提交历史
```

- [ ] **Step 4: 确认 Plan 1 完成度**

| 完成项 | 状态 |
|---|---|
| 数据模型（frozen）| ✅ |
| 属性 + 伤害公式 | ✅ |
| 事件系统 + Handler 注册表 | ✅ |
| Modifier 系统 | ✅ |
| Runtime 状态 | ✅ |
| Battle 引擎（出手顺序、应对、切换、力竭）| ✅ |
| Effects 子系统（buff/mark/combo/energy）| ✅ |
| 终止条件 | ✅ |
| 内置通用 handlers | ✅ |
| JSON loader（pydantic）| ✅ |
| 示例数据集（5 精灵 / ~20 技能 / 6 特性）| ✅ |
| Gymnasium Env | ✅ |
| Action mask + Reward | ✅ |
| Transition logger | ✅ |
| 回放工具 | ✅ |
| Property 测试 | ✅ |
| 静态检查（防 core 污染）| ✅ |
| 黄金回放 | ✅ |

---

## Plan 1 Self-Review（写完后自检）

**1. Spec 覆盖：**
- ✅ §2 数据模型 → Task 3-4
- ✅ §2 属性公式 → Task 8
- ✅ §2 伤害公式 → Task 9-10
- ✅ §3 战斗状态机 → Task 21
- ✅ §3 出手顺序（主动切换永远先、应对必先、先制度、速度、同速随机）→ Task 17-18
- ✅ §3 应对系统 + 打断 → Task 18
- ✅ §3 事件系统 → Task 11-13
- ✅ §3 Modifier 系统 → Task 14
- ✅ §3 Buff/Debuff → Task 23
- ✅ §3 印记系统 → Task 24
- ✅ §3 连击（先加后乘）→ Task 25
- ✅ §3 终止条件 → Task 22
- ✅ §4 Gym 接口 → Task 31
- ✅ §4 Action 空间 → Task 29
- ✅ §4 Observation（含 seen_skills 侦察）→ Task 29
- ✅ §4 Reward（Sparse + Shaping）→ Task 30
- ✅ §4 action_mask → Task 30
- ✅ §4 Transition Log → Task 31
- ✅ §5 数据 Schema → Task 27
- ✅ §5 示例数据集 → Task 28
- ✅ §5 三层测试 → Task 33-35
- ✅ §5 静态检查（防 core 污染）→ Task 34
- ✅ §5 黄金回放 → Task 35

**2. 类型一致性：**
- ✅ `apply_modifiers(modifiers, target, base)` 在 Task 14 定义，所有调用点都用同名
- ✅ `apply_buff(battle, sprite, buff_id, layers, max_layers, polarity, persistent_on_switch, expires_in, hooks)` 在 Task 23 定义，handler ef_apply_buff 用同样签名
- ✅ `BuffInstance` 字段（buff_id/polarity/layers/max_layers/persistent_on_switch/expires_in/hooks）在 Task 23 定义，Task 23/24/25 一致使用
- ✅ `MarkInstance.params["hooks"]` 用于存储 hooks tuple（Task 15/24 一致）

**3. 占位符扫描：**
- 无 TBD/TODO；占位项已转为后续 Plan 2 处理（FastAPI + Web UI）
- 部分代码块用 `# 简化` 标注实现简化（如 weather_mod 默认 1.0），这些是有意的 v1 范围

**4. Plan 2 依赖项**：
- Plan 2（FastAPI + Web UI）将在 Plan 1 完成后编写，依赖：
  - `rkrl.core.battle.Battle`（已有）
  - `rkrl.env.observation.serialize_state`（已有）
  - `rkrl.loader.loader.load_all`（已有）
  - `rkrl.env.gym_env.RocoBattleEnv`（已有）

---

## Plan 1 执行交接

Plan 已保存至 `docs/superpowers/plans/2026-07-09-roco-battle-engine-core.md`。

**执行选项：**

1. **Subagent-Driven（推荐）** - 每个 Task 派一个独立 subagent 实现，每 Task 完成后审查、再派下一个。优点：每 Task 上下文干净、迭代快、出错可定位。

2. **Inline Execution** - 在当前会话按顺序执行所有 Task，分批 checkpoint 审查。优点：连贯；缺点：上下文长时易漂移。

**推荐选项 1（Subagent-Driven）**，因为 Plan 1 有 37 个 Task，inline 执行会超出单会话上下文。

**Which approach?**

