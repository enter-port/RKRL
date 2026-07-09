# RKRL - 洛克王国对战环境

回合制对战环境，支持强化学习训练与可玩 Web UI。
- 设计文档：`docs/superpowers/specs/2026-07-09-roco-battle-env-design.md`
- Plan 1（Python 核心）：`docs/superpowers/plans/2026-07-09-roco-battle-engine-core.md`
- Plan 2（Web 服务 + UI）：`docs/superpowers/plans/2026-07-09-web-service-and-ui.md`

## 安装

```bash
python -m venv .venv
.venv/Scripts/python.exe -m pip install -U pip
.venv/Scripts/python.exe -m pip install -e ".[dev]"
```

## 运行测试

```bash
.venv/Scripts/python.exe -m pytest                # 全部测试
.venv/Scripts/python.exe -m pytest tests/unit -v            # 单测
.venv/Scripts/python.exe -m pytest tests/property -v        # property 测试
.venv/Scripts/python.exe -m pytest tests/integration -v     # 集成测试
.venv/Scripts/python.exe -m pytest tests/static_check -v    # 静态检查（防 core 污染）
```

## 快速开始

```python
from rkrl.loader.loader import load_all
from rkrl.core.battle import Battle
from rkrl.core.action import SkillAction, SwitchAction
from pathlib import Path

tc, sprites, abilities, skills = load_all(Path("rkrl/data"))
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

tc, sprites, abilities, skills = load_all(Path("rkrl/data"))
env = RocoBattleEnv(
    typechart=tc, abilities=abilities, skills=skills, sprites=sprites,
    side0_sprite_ids=["spr_ignis"]*6,
    side1_sprite_ids=["spr_draco"]*6,
    side1_policy="random",
)
obs, info = env.reset(seed=42)
# 用 SB3 的 MaskablePPO 训练（需 pip install sb3-contrib）
```

## 对局回放

```bash
# 先生成 log（用 gym env 的 get_transition_log）
.venv/Scripts/python.exe -m rkrl.tools.replay logs/battle_xxx.jsonl
```

## 数据扩展

精灵/技能/特性都是 `rkrl/data/*.json`。新增只需写 JSON；引擎自动加载。
参考 `rkrl/data/sprites/spr_ignis.json` 等示例。

## 架构

三层架构 — 数据层(JSON) / 注册表层(handler registry) / 引擎层(event bus + state machine)。
引擎核心零具体效果硬编码，所有"扣血/能力升降/印记"等由 JSON + 通用 handler 驱动。
`tests/static_check/` 自动扫描 `core/` 防止具体效果名污染。

## Web UI（Plan 2）

### 启动后端

```bash
.venv/Scripts/python.exe -m pip install -e ".[api]"
.venv/Scripts/python.exe -m uvicorn api.server:app --reload --port 8000
```

### 启动前端

```bash
cd web
npm install
npm run dev
# 浏览器打开 http://localhost:5173
```

### 玩法

1. 在表单里填队伍（默认 6 只精灵 id）
2. 选择对手：随机 AI 或人类
3. 点"创建并加入"
4. 用技能按钮 / 切换按钮 / 聚能按钮 操作
5. 灰色按钮 = 当前不可用（能量不足、力竭等）
6. 战斗日志显示事件流；调试面板可看完整 state JSON
