# 洛克王国对战环境 - Plan 2: Web 服务与 UI 实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在 Plan 1 完成的 Python 核心之上，构建 FastAPI WebSocket 后端 + React/Vite TypeScript 前端，提供人类玩家可玩可调试的 Web UI。

**Architecture:** FastAPI 提供 REST（配置/数据查询）+ WebSocket（实时对战事件流）。React 前端通过 WS 提交动作、订阅事件。后端维护 BattleRegistry 管理多场对战，双方动作同步后才 `resolve_turn`。

**Tech Stack:** Python: FastAPI / Uvicorn / Pydantic / websockets。前端: Vite / React / TypeScript / Zustand / ws

**依赖**: Plan 1 已完成（`rkrl.core.battle.Battle`、`rkrl.env.*`、`rkrl.loader.loader.load_all` 等）

**Spec 引用:** `docs/superpowers/specs/2026-07-09-roco-battle-env-design.md` §4.6/4.7/4.8

---

## File Structure

```
api/                               # FastAPI 后端（与 rkrl/ 同级）
├── __init__.py
├── server.py                      # FastAPI app + uvicorn 入口
├── schemas.py                     # Pydantic 请求/响应模型
├── battle_registry.py             # 内存战斗存储 + 同步管理
├── routes/
│   ├── __init__.py
│   ├── battle.py                  # POST/GET /api/battle/*
│   ├── data.py                    # GET /api/data/*
│   └── replay.py                  # POST /api/replay/*
└── ws/
    ├── __init__.py
    ├── manager.py                 # WS 连接管理
    └── protocol.py                # 消息类型定义

web/                               # 独立 npm 包
├── package.json
├── vite.config.ts
├── tsconfig.json
├── index.html
└── src/
    ├── main.tsx
    ├── App.tsx
    ├── api/
    │   ├── client.ts              # REST + WS 客户端
    │   └── types.ts               # 与后端 schema 对齐
    ├── store/
    │   └── battleStore.ts         # Zustand 状态管理
    ├── components/
    │   ├── BattleField.tsx        # 主战斗区（双方精灵 + 场地）
    │   ├── SpriteCard.tsx         # 单只精灵展示
    │   ├── ActionBar.tsx          # 技能 + 切换 + 聚能按钮
    │   ├── MagicPoints.tsx        # 双方魔力值显示
    │   ├── BuffList.tsx           # 增益/减益/印记显示
    │   ├── BattleLog.tsx          # 滚动事件流
    │   ├── TeamBench.tsx          # 背包精灵缩略图
    │   └── DebugPanel.tsx         # 开发模式 BattleState JSON
    └── styles/
        └── main.css

tests/api/                         # 后端测试
├── test_routes.py
├── test_websocket.py
└── test_registry.py
```

---

## Phase 1: FastAPI 脚手架

### Task 1: 后端依赖与 server.py

**Files:**
- Modify: `pyproject.toml`（加 fastapi/uvicorn/websockets 可选依赖）
- Create: `api/__init__.py`
- Create: `api/server.py`
- Test: `tests/api/test_server_smoke.py`

- [ ] **Step 1: 更新 pyproject.toml**

在 `[project.optional-dependencies]` 加：
```toml
[project.optional-dependencies]
dev = ["pytest>=8.0", "hypothesis>=6.100", "pytest-cov>=5.0", "httpx>=0.27"]
api = ["fastapi>=0.110", "uvicorn[standard]>=0.27", "websockets>=12.0", "httpx>=0.27"]
```

- [ ] **Step 2: 写 smoke 测试**

`tests/api/test_server_smoke.py`:
```python
import pytest
from fastapi.testclient import TestClient
from api.server import app


def test_root_returns_metadata():
    client = TestClient(app)
    r = client.get("/")
    assert r.status_code == 200
    data = r.json()
    assert data["name"] == "RKRL Battle API"
    assert "version" in data


def test_health_check():
    client = TestClient(app)
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}
```

- [ ] **Step 3: 运行测试确认失败**

```bash
pip install -e ".[api,dev]"
pytest tests/api/test_server_smoke.py -v
```
Expected: FAIL with ImportError

- [ ] **Step 4: 实现 server.py**

`api/__init__.py`:
```python
"""FastAPI Web 服务。"""
```

`api/server.py`:
```python
"""FastAPI 入口。"""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from rkrl import __version__


def create_app() -> FastAPI:
    app = FastAPI(title="RKRL Battle API", version=__version__)

    # CORS（开发环境允许 localhost）
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/")
    async def root():
        return {"name": "RKRL Battle API", "version": __version__}

    @app.get("/health")
    async def health():
        return {"status": "ok"}

    # 注册路由（后续 Task 实现）
    # from api.routes import battle, data, replay
    # app.include_router(battle.router, prefix="/api")
    # app.include_router(data.router, prefix="/api")
    # app.include_router(replay.router, prefix="/api")

    return app


app = create_app()


def main():
    """本地启动：uvicorn api.server:app --reload --port 8000"""
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)


if __name__ == "__main__":
    main()
```

- [ ] **Step 5: 运行测试确认通过**

```bash
pytest tests/api/test_server_smoke.py -v
```
Expected: 2 passed

- [ ] **Step 6: 提交**

```bash
git add pyproject.toml api/__init__.py api/server.py tests/api/test_server_smoke.py
git commit -m "feat(api): scaffold FastAPI server with health check"
```

---

## Phase 2: API Schemas

### Task 2: Pydantic API schemas

**Files:**
- Create: `api/schemas.py`
- Test: `tests/api/test_schemas.py`

- [ ] **Step 1: 写失败测试**

`tests/api/test_schemas.py`:
```python
import pytest
from api.schemas import (
    BattleConfig, BattleCreateRequest, BattleSnapshot,
    ActionRequest, WSMessage,
)


def test_battle_create_request_valid():
    req = BattleCreateRequest(
        side0_sprite_ids=["spr_ignis"] * 6,
        side1_sprite_ids=["spr_draco"] * 6,
        seed=42,
    )
    assert req.seed == 42


def test_battle_snapshot_has_required_fields():
    snap = BattleSnapshot(
        battle_id="b1", turn=0, ended=False, winner=None,
        sides=[{"magic_points": 4, "active": None, "bag": [], "positive_mark": None, "negative_mark": None}] * 2,
        weather=None, weather_turns=0,
    )
    assert snap.battle_id == "b1"


def test_action_request_skill():
    a = ActionRequest(kind="skill", index=2)
    assert a.kind == "skill"
    assert a.index == 2


def test_ws_message_state():
    m = WSMessage(type="state", state={"turn": 0}, turn=0, state_hash="abc")
    assert m.type == "state"


def test_ws_message_action_request_msg():
    m = WSMessage(type="action_request", side="p1", legal_actions=[0, 1, 2])
    assert m.legal_actions == [0, 1, 2]
```

- [ ] **Step 2: 运行测试确认失败**

```bash
pytest tests/api/test_schemas.py -v
```
Expected: FAIL with ImportError

- [ ] **Step 3: 实现 schemas.py**

`api/schemas.py`:
```python
"""API 请求/响应 Pydantic 模型。"""
from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, Field


class BattleCreateRequest(BaseModel):
    side0_sprite_ids: list[str] = Field(..., min_length=6, max_length=6)
    side1_sprite_ids: list[str] = Field(..., min_length=6, max_length=6)
    side0_abilities: list[str] | None = None
    side1_abilities: list[str] | None = None
    side1_policy: Literal["random", "rule", "human"] = "human"
    seed: int | None = None


class BattleConfig(BaseModel):
    battle_id: str
    side0_sprite_ids: list[str]
    side1_sprite_ids: list[str]
    seed: int | None


class SpriteSnapshot(BaseModel):
    id: str
    name: str
    types: list[str]
    hp: int
    hp_max: int
    hp_ratio: float
    energy: int
    fainted: bool
    seen_skills: list[str] = []
    stat_stages: dict[str, int] | None = None
    active_buffs: list[dict] | None = None


class SideSnapshot(BaseModel):
    magic_points: int
    active: SpriteSnapshot | None
    bag: list[SpriteSnapshot]
    positive_mark: dict | None
    negative_mark: dict | None


class BattleSnapshot(BaseModel):
    battle_id: str
    turn: int
    ended: bool
    winner: int | None
    sides: list[SideSnapshot]
    weather: str | None
    weather_turns: int


class ActionRequest(BaseModel):
    kind: Literal["skill", "switch"]
    index: int


class WSMessage(BaseModel):
    """WS 双向消息封装。"""
    type: Literal[
        "state", "event", "action_request", "battle_end",
        "action", "sync_request", "ping", "pong",
    ]
    # 不同 type 用不同字段
    state: dict | None = None
    event: dict | None = None
    side: Literal["p1", "p2"] | None = None
    legal_actions: list[int] | None = None
    winner: int | None = None
    action: dict | None = None
    turn: int | None = None
    state_hash: str | None = None


class BattleCreated(BaseModel):
    battle_id: str
    config: BattleConfig


class ErrorResponse(BaseModel):
    error: str
    detail: str | None = None
```

- [ ] **Step 4: 运行测试确认通过**

```bash
pytest tests/api/test_schemas.py -v
```
Expected: 5 passed

- [ ] **Step 5: 提交**

```bash
git add api/schemas.py tests/api/test_schemas.py
git commit -m "feat(api): add pydantic schemas for battle/action/WS messages"
```

---

## Phase 3: BattleRegistry（战斗状态管理）

### Task 3: Registry 与同步机制

**Files:**
- Create: `api/battle_registry.py`
- Test: `tests/api/test_registry.py`

- [ ] **Step 1: 写失败测试**

`tests/api/test_registry.py`:
```python
import pytest
from pathlib import Path
from api.battle_registry import BattleRegistry, BattleSession


@pytest.fixture
def registry():
    return BattleRegistry(data_dir=Path("data"))


def test_create_battle(registry):
    session = registry.create_battle(
        side0_sprite_ids=["spr_ignis"] * 6,
        side1_sprite_ids=["spr_draco"] * 6,
        seed=42,
    )
    assert session.battle_id.startswith("battle_")
    assert session.battle.state.sides[0].magic_points == 4


def test_get_battle(registry):
    session = registry.create_battle(
        side0_sprite_ids=["spr_ignis"] * 6,
        side1_sprite_ids=["spr_draco"] * 6,
        seed=42,
    )
    got = registry.get_battle(session.battle_id)
    assert got is session


def test_get_nonexistent_raises(registry):
    with pytest.raises(KeyError):
        registry.get_battle("nope")


def test_submit_action_p0(registry):
    session = registry.create_battle(
        side0_sprite_ids=["spr_ignis"] * 6,
        side1_sprite_ids=["spr_draco"] * 6,
        seed=42,
    )
    # 提交 P0 动作（聚能 index = len(learnable_skills)）
    gather_idx = len(session.battle.state.sides[0].active.sprite.learnable_skills)
    done = registry.submit_action(session.battle_id, side=0, action_kind="skill", action_index=gather_idx)
    # 还未 resolve（P1 未提交）
    assert done is False
    assert session.battle.state.turn == 0


def test_submit_both_actions_resolves(registry):
    session = registry.create_battle(
        side0_sprite_ids=["spr_ignis"] * 6,
        side1_sprite_ids=["spr_draco"] * 6,
        seed=42,
    )
    g0 = len(session.battle.state.sides[0].active.sprite.learnable_skills)
    g1 = len(session.battle.state.sides[1].active.sprite.learnable_skills)
    registry.submit_action(session.battle_id, side=0, action_kind="skill", action_index=g0)
    done = registry.submit_action(session.battle_id, side=1, action_kind="skill", action_index=g1)
    assert done is True
    assert session.battle.state.turn == 1


def test_submit_with_policy_opponent(registry):
    """side1_policy='random' 时，提交 P0 后自动 resolve。"""
    session = registry.create_battle(
        side0_sprite_ids=["spr_ignis"] * 6,
        side1_sprite_ids=["spr_draco"] * 6,
        seed=42, side1_policy="random",
    )
    g0 = len(session.battle.state.sides[0].active.sprite.learnable_skills)
    done = registry.submit_action(session.battle_id, side=0, action_kind="skill", action_index=g0)
    assert done is True
```

- [ ] **Step 2: 运行测试确认失败**

```bash
pytest tests/api/test_registry.py -v
```
Expected: FAIL with ImportError

- [ ] **Step 3: 实现 battle_registry.py**

`api/battle_registry.py`:
```python
"""战斗状态注册表：管理多场对战、双方动作同步。"""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from rkrl.core.action import SkillAction, SwitchAction
from rkrl.core.battle import Battle
from rkrl.loader.loader import load_all


@dataclass
class BattleSession:
    battle_id: str
    battle: Battle
    side0_action: dict | None = None  # {"kind": ..., "index": ...}
    side1_action: dict | None = None
    side1_policy: Literal["random", "rule", "human"] = "human"
    event_buffer: list[dict] = field(default_factory=list)


class BattleRegistry:
    def __init__(self, data_dir: Path | str = "data"):
        self.data_dir = Path(data_dir)
        self._typechart, self._sprites, self._abilities, self._skills = load_all(self.data_dir)
        self._sessions: dict[str, BattleSession] = {}

    def create_battle(
        self,
        side0_sprite_ids: list[str],
        side1_sprite_ids: list[str],
        side0_abilities: list[str] | None = None,
        side1_abilities: list[str] | None = None,
        side1_policy: Literal["random", "rule", "human"] = "human",
        seed: int | None = None,
    ) -> BattleSession:
        battle_id = f"battle_{uuid.uuid4().hex[:12]}"
        side0_sprites = [self._sprites[sid] for sid in side0_sprite_ids]
        side1_sprites = [self._sprites[sid] for sid in side1_sprite_ids]
        battle = Battle(
            typechart=self._typechart,
            abilities=self._abilities,
            skills=self._skills,
            side0_sprites=side0_sprites,
            side1_sprites=side1_sprites,
            side0_abilities=side0_abilities,
            side1_abilities=side1_abilities,
            side0_is_ai=False,
            side1_is_ai=(side1_policy != "human"),
            seed=seed,
        )
        session = BattleSession(
            battle_id=battle_id, battle=battle,
            side1_policy=side1_policy,
        )
        self._sessions[battle_id] = session
        return session

    def get_battle(self, battle_id: str) -> BattleSession:
        if battle_id not in self._sessions:
            raise KeyError(f"unknown battle_id: {battle_id}")
        return self._sessions[battle_id]

    def submit_action(
        self, battle_id: str, side: int,
        action_kind: Literal["skill", "switch"],
        action_index: int,
    ) -> bool:
        """提交一方动作。返回是否触发了 resolve。"""
        session = self.get_battle(battle_id)
        if session.battle.state.ended:
            raise RuntimeError("battle already ended")

        action_dict = {"kind": action_kind, "index": action_index}
        if side == 0:
            session.side0_action = action_dict
        else:
            session.side1_action = action_dict

        # side1 用 policy 自动补动作
        if session.side1_policy != "human" and session.side0_action is not None and session.side1_action is None:
            session.side1_action = self._pick_policy_action(session)

        # 双方都提交了 → resolve
        if session.side0_action is not None and session.side1_action is not None:
            self._resolve_turn(session)
            return True
        return False

    def _pick_policy_action(self, session: BattleSession) -> dict:
        import random
        mask = session.battle.action_mask(side_idx=1)
        legal = [i for i, m in enumerate(mask) if m]
        if not legal:
            # 力竭补位
            side = session.battle.state.sides[1]
            for i, sprite in enumerate(side.bag):
                if not sprite.fainted and i != side.active_index:
                    return {"kind": "switch", "index": i}
            return {"kind": "switch", "index": 0}
        # v1: 随机
        n = random.choice(legal)
        if n < 8:
            return {"kind": "skill", "index": n}
        return {"kind": "switch", "index": n - 8}

    def _resolve_turn(self, session: BattleSession) -> None:
        from rkrl import config
        a0 = session.side0_action
        a1 = session.side1_action
        actions = []
        for side_idx, a in [(0, a0), (1, a1)]:
            if a["kind"] == "skill":
                actions.append(SkillAction(side=side_idx, skill_index=a["index"]))
            else:
                actions.append(SwitchAction(side=side_idx, target_index=a["index"]))

        session.battle.resolve_turn(actions)

        # 力竭补位（自动）
        for side_idx in (0, 1):
            side = session.battle.state.sides[side_idx]
            if side.active.fainted and side.has_alive_sprite():
                for i, sprite in enumerate(side.bag):
                    if not sprite.fainted:
                        session.battle.forced_replace(side_idx=side_idx, target_index=i)
                        break

        # 清空 action 缓存
        session.side0_action = None
        session.side1_action = None

    def remove_battle(self, battle_id: str) -> None:
        self._sessions.pop(battle_id, None)
```

- [ ] **Step 4: 运行测试确认通过**

```bash
pytest tests/api/test_registry.py -v
```
Expected: 6 passed

- [ ] **Step 5: 提交**

```bash
git add api/battle_registry.py tests/api/test_registry.py
git commit -m "feat(api): implement BattleRegistry with action sync"
```

---

## Phase 4: REST 路由

### Task 4: Battle / Data / Replay 路由

**Files:**
- Create: `api/routes/__init__.py`
- Create: `api/routes/battle.py`
- Create: `api/routes/data.py`
- Modify: `api/server.py`（注册路由）
- Test: `tests/api/test_routes.py`

- [ ] **Step 1: 写失败测试**

`tests/api/test_routes.py`:
```python
import pytest
from fastapi.testclient import TestClient
from api.server import app


@pytest.fixture
def client():
    return TestClient(app)


def test_create_battle_endpoint(client):
    r = client.post("/api/battle/create", json={
        "side0_sprite_ids": ["spr_ignis"] * 6,
        "side1_sprite_ids": ["spr_draco"] * 6,
        "seed": 42,
    })
    assert r.status_code == 200
    data = r.json()
    assert "battle_id" in data
    assert data["config"]["seed"] == 42


def test_get_battle_state(client):
    create = client.post("/api/battle/create", json={
        "side0_sprite_ids": ["spr_ignis"] * 6,
        "side1_sprite_ids": ["spr_draco"] * 6,
        "seed": 42,
    }).json()
    bid = create["battle_id"]
    r = client.get(f"/api/battle/{bid}")
    assert r.status_code == 200
    state = r.json()
    assert state["battle_id"] == bid
    assert state["turn"] == 0


def test_submit_action_rest(client):
    create = client.post("/api/battle/create", json={
        "side0_sprite_ids": ["spr_ignis"] * 6,
        "side1_sprite_ids": ["spr_draco"] * 6,
        "seed": 42,
        "side1_policy": "random",
    }).json()
    bid = create["battle_id"]
    r = client.post(f"/api/battle/{bid}/action", json={"kind": "skill", "index": 3})
    assert r.status_code == 200
    data = r.json()
    assert data["resolved"] is True


def test_data_sprites_list(client):
    r = client.get("/api/data/sprites")
    assert r.status_code == 200
    sprites = r.json()
    assert "spr_ignis" in sprites
```

- [ ] **Step 2: 运行测试确认失败**

```bash
pytest tests/api/test_routes.py -v
```
Expected: FAIL

- [ ] **Step 3: 实现路由**

`api/routes/__init__.py`:
```python
"""REST 路由。"""
```

`api/routes/battle.py`:
```python
"""对战创建/查询/动作。"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException

from api.battle_registry import get_registry
from api.schemas import (
    BattleCreateRequest, BattleCreated, BattleSnapshot, ActionRequest,
)
from rkrl.env.observation import serialize_state

router = APIRouter()


@router.post("/battle/create", response_model=BattleCreated)
async def create_battle(req: BattleCreateRequest) -> BattleCreated:
    reg = get_registry()
    session = reg.create_battle(
        side0_sprite_ids=req.side0_sprite_ids,
        side1_sprite_ids=req.side1_sprite_ids,
        side0_abilities=req.side0_abilities,
        side1_abilities=req.side1_abilities,
        side1_policy=req.side1_policy,
        seed=req.seed,
    )
    from api.schemas import BattleConfig
    return BattleCreated(
        battle_id=session.battle_id,
        config=BattleConfig(
            battle_id=session.battle_id,
            side0_sprite_ids=req.side0_sprite_ids,
            side1_sprite_ids=req.side1_sprite_ids,
            seed=req.seed if req.seed is not None else 0,
        ),
    )


@router.get("/battle/{battle_id}")
async def get_battle(battle_id: str) -> dict:
    reg = get_registry()
    try:
        session = reg.get_battle(battle_id)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"battle {battle_id} not found")
    state = session.battle.state
    return _to_snapshot(battle_id, session)


@router.post("/battle/{battle_id}/action")
async def submit_action(battle_id: str, action: ActionRequest) -> dict:
    reg = get_registry()
    try:
        resolved = reg.submit_action(
            battle_id=battle_id, side=0,
            action_kind=action.kind, action_index=action.index,
        )
    except KeyError:
        raise HTTPException(status_code=404, detail="battle not found")
    except RuntimeError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {
        "resolved": resolved,
        "state": _to_snapshot(battle_id, reg.get_battle(battle_id)),
    }


def _to_snapshot(battle_id: str, session) -> dict:
    """把 BattleState 序列化为 BattleSnapshot 兼容的 dict。"""
    obs = serialize_state(session.battle, perspective=0)
    # perspective=0 视角对前端（玩家）；但 API 应该返回双方信息
    obs_p1 = serialize_state(session.battle, perspective=1)
    # 重组：返回 sides[0]=P0 视角，sides[1]=P1 视角（双方都看自己的 active 完整信息）
    return {
        "battle_id": battle_id,
        "turn": session.battle.state.turn,
        "ended": session.battle.state.ended,
        "winner": session.battle.state.winner,
        "sides": [obs["self"], obs_p1["self"]],
        "weather": session.battle.state.weather,
        "weather_turns": session.battle.state.weather_turns,
    }
```

`api/routes/data.py`:
```python
"""数据浏览。"""
from __future__ import annotations

from fastapi import APIRouter

from api.battle_registry import get_registry

router = APIRouter()


@router.get("/data/sprites")
async def list_sprites() -> dict:
    reg = get_registry()
    return {sid: {"name": s.name, "types": list(s.types)} for sid, s in reg._sprites.items()}


@router.get("/data/sprites/{sprite_id}")
async def get_sprite(sprite_id: str) -> dict:
    reg = get_registry()
    if sprite_id not in reg._sprites:
        from fastapi import HTTPException
        raise HTTPException(status_code=404)
    s = reg._sprites[sprite_id]
    return {
        "id": s.id, "name": s.name, "types": list(s.types),
        "base": {"hp": s.base.hp, "atk": s.base.atk, "matk": s.base.matk,
                "df": s.base.df, "mdf": s.base.mdf, "spd": s.base.spd},
        "learnable_skills": list(s.learnable_skills),
        "default_ability": s.default_ability,
    }


@router.get("/data/skills")
async def list_skills() -> dict:
    reg = get_registry()
    return {sid: {"name": s.name, "skill_type": s.skill_type,
                  "damage_class": s.damage_class, "tactic_class": s.tactic_class,
                  "power": s.power, "energy_cost": s.energy_cost}
            for sid, s in reg._skills.items()}
```

修改 `api/battle_registry.py` 加全局单例：
```python
# 文件末尾追加
_REGISTRY_SINGLETON: BattleRegistry | None = None


def get_registry() -> BattleRegistry:
    global _REGISTRY_SINGLETON
    if _REGISTRY_SINGLETON is None:
        _REGISTRY_SINGLETON = BattleRegistry()
    return _REGISTRY_SINGLETON
```

修改 `api/server.py` 注册路由：
```python
# 在 create_app() 内的 health 之后加：
from api.routes import battle, data
app.include_router(battle.router, prefix="/api")
app.include_router(data.router, prefix="/api")
```

- [ ] **Step 4: 运行测试确认通过**

```bash
pytest tests/api/test_routes.py -v
```
Expected: 4 passed

- [ ] **Step 5: 提交**

```bash
git add api/routes/ api/server.py api/battle_registry.py tests/api/test_routes.py
git commit -m "feat(api): add battle/data REST routes"
```

---

## Phase 5: WebSocket 协议

### Task 5: WS 连接管理与事件流

**Files:**
- Create: `api/ws/__init__.py`
- Create: `api/ws/manager.py`
- Create: `api/ws/protocol.py`
- Modify: `api/server.py`（加 WS 端点）
- Test: `tests/api/test_websocket.py`

- [ ] **Step 1: 写失败测试**

`tests/api/test_websocket.py`:
```python
import pytest
from fastapi.testclient import TestClient
from api.server import app


@pytest.fixture
def client():
    return TestClient(app)


def test_ws_connect_and_receive_initial_state(client):
    # 先建一场对战
    create = client.post("/api/battle/create", json={
        "side0_sprite_ids": ["spr_ignis"] * 6,
        "side1_sprite_ids": ["spr_draco"] * 6,
        "seed": 42,
        "side1_policy": "random",
    }).json()
    bid = create["battle_id"]

    with client.websocket_connect(f"/api/battle/{bid}/stream?side=p1") as ws:
        # 连上后应立即收到 state + action_request
        msg1 = ws.receive_json()
        assert msg1["type"] == "state"
        assert msg1["turn"] == 0
        msg2 = ws.receive_json()
        assert msg2["type"] == "action_request"
        assert msg2["side"] == "p1"


def test_ws_submit_action(client):
    create = client.post("/api/battle/create", json={
        "side0_sprite_ids": ["spr_ignis"] * 6,
        "side1_sprite_ids": ["spr_draco"] * 6,
        "seed": 42,
        "side1_policy": "random",
    }).json()
    bid = create["battle_id"]

    with client.websocket_connect(f"/api/battle/{bid}/stream?side=p1") as ws:
        ws.receive_json()  # state
        ws.receive_json()  # action_request

        # 提交一个合法动作（聚能 index = len(learnable_skills) = 3）
        ws.send_json({"type": "action", "action": {"kind": "skill", "index": 3}})

        # 收到新 state
        msg = ws.receive_json()
        assert msg["type"] in ("state", "event")
```

- [ ] **Step 2: 运行测试确认失败**

```bash
pytest tests/api/test_websocket.py -v
```
Expected: FAIL

- [ ] **Step 3: 实现 WS 协议**

`api/ws/__init__.py`:
```python
"""WebSocket 子系统。"""
```

`api/ws/protocol.py`:
```python
"""WS 协议辅助：消息构造。"""
from __future__ import annotations

import hashlib
import json
from typing import Any


def make_state_msg(state: dict, turn: int) -> dict:
    state_str = json.dumps(state, sort_keys=True, default=str)
    state_hash = hashlib.md5(state_str.encode()).hexdigest()[:8]
    return {
        "type": "state", "state": state, "turn": turn, "state_hash": state_hash,
    }


def make_event_msg(event: dict) -> dict:
    return {"type": "event", "event": event}


def make_action_request(side: str, legal_actions: list[int]) -> dict:
    return {"type": "action_request", "side": side, "legal_actions": legal_actions}


def make_battle_end(winner: int | None) -> dict:
    return {"type": "battle_end", "winner": winner}
```

`api/ws/manager.py`:
```python
"""WS 连接管理：每场对战一个 manager，跟踪双方 WS 客户端。"""
from __future__ import annotations

import asyncio
from dataclasses import dataclass, field


@dataclass
class WSConnection:
    """单个 WS 客户端封装。"""
    side: str  # "p1" / "p2"
    send_queue: asyncio.Queue = field(default_factory=asyncio.Queue)

    async def send(self, msg: dict) -> None:
        await self.send_queue.put(msg)

    async def recv(self) -> dict:
        return await self.send_queue.get()


@dataclass
class BattleWSManager:
    """一场对战的 WS 客户端管理。"""
    connections: dict[str, WSConnection] = field(default_factory=dict)  # side → conn

    def add(self, side: str, conn: WSConnection) -> None:
        self.connections[side] = conn

    def remove(self, side: str) -> None:
        self.connections.pop(side, None)

    async def broadcast(self, msg: dict) -> None:
        for conn in self.connections.values():
            await conn.send(msg)

    async def send_to(self, side: str, msg: dict) -> None:
        if side in self.connections:
            await self.connections[side].send(msg)


# 全局：battle_id → manager
_MANAGERS: dict[str, BattleWSManager] = {}


def get_manager(battle_id: str) -> BattleWSManager:
    if battle_id not in _MANAGERS:
        _MANAGERS[battle_id] = BattleWSManager()
    return _MANAGERS[battle_id]


def remove_manager(battle_id: str) -> None:
    _MANAGERS.pop(battle_id, None)
```

修改 `api/server.py` 加 WS 端点（在 routes 注册后）：
```python
# 在 create_app() 内加：
from fastapi import WebSocket, WebSocketDisconnect, Query
from api.battle_registry import get_registry
from api.ws.manager import get_manager, WSConnection
from api.ws.protocol import (
    make_state_msg, make_action_request, make_battle_end,
)
from rkrl.env.observation import serialize_state

@app.websocket("/api/battle/{battle_id}/stream")
async def battle_ws(websocket: WebSocket, battle_id: str,
                    side: str = Query(..., regex="^(p1|p2)$")):
    await websocket.accept()
    reg = get_registry()
    try:
        session = reg.get_battle(battle_id)
    except KeyError:
        await websocket.send_json({"type": "battle_end", "winner": None,
                                   "error": "battle not found"})
        await websocket.close()
        return

    side_int = 0 if side == "p1" else 1
    mgr = get_manager(battle_id)
    conn = WSConnection(side=side)
    mgr.add(side, conn)

    try:
        # 推送初始 state
        state = _build_ws_state(session, side_int)
        await websocket.send_json(make_state_msg(state, session.battle.state.turn))
        # 推送 action_request
        mask = session.battle.action_mask(side_idx=side_int)
        legal = [i for i, m in enumerate(mask) if m]
        await websocket.send_json(make_action_request(side=side, legal_actions=legal))

        while True:
            msg = await websocket.receive_json()
            if msg.get("type") == "ping":
                await websocket.send_json({"type": "pong"})
                continue
            if msg.get("type") == "sync_request":
                state = _build_ws_state(session, side_int)
                await websocket.send_json(make_state_msg(state, session.battle.state.turn))
                continue
            if msg.get("type") == "action":
                action = msg.get("action", {})
                resolved = reg.submit_action(
                    battle_id=battle_id, side=side_int,
                    action_kind=action.get("kind", "skill"),
                    action_index=action.get("index", 0),
                )
                if resolved:
                    # 推送新 state 给所有连接
                    for s_int, s_name in [(0, "p1"), (1, "p2")]:
                        new_state = _build_ws_state(session, s_int)
                        await mgr.send_to(s_name, make_state_msg(new_state, session.battle.state.turn))
                    if session.battle.state.ended:
                        await mgr.broadcast(make_battle_end(session.battle.state.winner))
                        break
                    # 推送下一次 action_request
                    for s_int, s_name in [(0, "p1"), (1, "p2")]:
                        m = session.battle.action_mask(side_idx=s_int)
                        lg = [i for i, x in enumerate(m) if x]
                        await mgr.send_to(s_name, make_action_request(side=s_name, legal_actions=lg))

    except WebSocketDisconnect:
        mgr.remove(side)


def _build_ws_state(session, side_int: int) -> dict:
    """从 side_int 视角构造 state。"""
    return serialize_state(session.battle, perspective=side_int)
```

- [ ] **Step 4: 运行测试确认通过**

```bash
pytest tests/api/test_websocket.py -v
```
Expected: 2 passed

- [ ] **Step 5: 提交**

```bash
git add api/ws/ api/server.py tests/api/test_websocket.py
git commit -m "feat(api): implement WebSocket protocol for real-time battle"
```

---

<!-- Phase 6-11 (前端) 见下一条消息 -->

---

## Phase 6: TypeScript 项目脚手架

### Task 6: Vite + React + TS 初始化

**Files:**
- Create: `web/package.json`
- Create: `web/vite.config.ts`
- Create: `web/tsconfig.json`
- Create: `web/index.html`
- Create: `web/src/main.tsx`
- Create: `web/src/App.tsx`
- Create: `web/src/styles/main.css`

- [ ] **Step 1: 创建 web/ 目录与 package.json**

```bash
cd "D:\博士\RKRL"
mkdir -p web/src
```

`web/package.json`:
```json
{
  "name": "rkrl-web",
  "private": true,
  "version": "0.1.0",
  "type": "module",
  "scripts": {
    "dev": "vite",
    "build": "tsc && vite build",
    "preview": "vite preview",
    "test": "vitest",
    "lint": "tsc --noEmit"
  },
  "dependencies": {
    "react": "^18.3.0",
    "react-dom": "^18.3.0",
    "zustand": "^4.5.0"
  },
  "devDependencies": {
    "@types/react": "^18.3.0",
    "@types/react-dom": "^18.3.0",
    "@vitejs/plugin-react": "^4.3.0",
    "typescript": "^5.5.0",
    "vite": "^5.3.0",
    "vitest": "^2.0.0"
  }
}
```

- [ ] **Step 2: 写 vite/tsconfig/index.html/main.tsx**

`web/vite.config.ts`:
```typescript
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": "http://localhost:8000",
    },
  },
});
```

`web/tsconfig.json`:
```json
{
  "compilerOptions": {
    "target": "ES2022",
    "lib": ["ES2022", "DOM"],
    "module": "ESNext",
    "moduleResolution": "Bundler",
    "jsx": "react-jsx",
    "strict": true,
    "esModuleInterop": true,
    "skipLibCheck": true,
    "outDir": "./dist",
    "baseUrl": ".",
    "paths": {
      "@/*": ["src/*"]
    }
  },
  "include": ["src"]
}
```

`web/index.html`:
```html
<!doctype html>
<html lang="zh-CN">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>RKRL 对战</title>
  </head>
  <body>
    <div id="root"></div>
    <script type="module" src="/src/main.tsx"></script>
  </body>
</html>
```

`web/src/main.tsx`:
```typescript
import React from "react";
import ReactDOM from "react-dom/client";
import App from "./App";
import "./styles/main.css";

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);
```

`web/src/App.tsx`:
```typescript
export default function App() {
  return (
    <div className="app">
      <h1>RKRL 对战环境</h1>
      <p>加载中...</p>
    </div>
  );
}
```

`web/src/styles/main.css`:
```css
:root {
  --primary: #4f46e5;
  --bg: #0f172a;
  --fg: #e2e8f0;
}
* { box-sizing: border-box; }
body {
  margin: 0;
  background: var(--bg);
  color: var(--fg);
  font-family: system-ui, sans-serif;
}
.app { padding: 2rem; max-width: 1200px; margin: 0 auto; }
h1 { color: var(--primary); }
```

- [ ] **Step 3: 验证可启动（手动）**

```bash
cd web
npm install
npm run dev
# 浏览器打开 http://localhost:5173，应该看到 "RKRL 对战环境"
# Ctrl+C 退出
```

- [ ] **Step 4: 验证 tsc 通过**

```bash
cd web
npm run lint
```
Expected: 无错误。

- [ ] **Step 5: 提交**

```bash
cd ..
git add web/
git commit -m "feat(web): scaffold Vite + React + TypeScript project"
```

---

## Phase 7: API Client 与类型定义

### Task 7: 类型定义与 REST/WS 客户端

**Files:**
- Create: `web/src/api/types.ts`
- Create: `web/src/api/client.ts`
- Test: `web/src/api/__tests__/client.test.ts`

- [ ] **Step 1: 写失败测试**

`web/src/api/__tests__/client.test.ts`:
```typescript
import { describe, it, expect, vi, beforeEach } from "vitest";
import { parseWSMessage, encodeWSAction, isActionLegal } from "../client";

describe("parseWSMessage", () => {
  it("parses state message", () => {
    const msg = parseWSMessage(JSON.stringify({
      type: "state", state: { turn: 5 }, turn: 5, state_hash: "abc",
    }));
    expect(msg.type).toBe("state");
    expect(msg.turn).toBe(5);
  });

  it("parses action_request message", () => {
    const msg = parseWSMessage(JSON.stringify({
      type: "action_request", side: "p1", legal_actions: [0, 1, 2],
    }));
    expect(msg.type).toBe("action_request");
    expect(msg.legal_actions).toEqual([0, 1, 2]);
  });
});

describe("encodeWSAction", () => {
  it("encodes skill action", () => {
    const json = encodeWSAction({ kind: "skill", index: 2 });
    const parsed = JSON.parse(json);
    expect(parsed.type).toBe("action");
    expect(parsed.action.kind).toBe("skill");
  });

  it("encodes switch action", () => {
    const json = encodeWSAction({ kind: "switch", index: 3 });
    const parsed = JSON.parse(json);
    expect(parsed.action.index).toBe(3);
  });
});

describe("isActionLegal", () => {
  it("returns true when action in legal list", () => {
    expect(isActionLegal({ kind: "skill", index: 1 }, [0, 1, 2], 8)).toBe(true);
  });

  it("returns false when action not in legal list", () => {
    expect(isActionLegal({ kind: "skill", index: 5 }, [0, 1, 2], 8)).toBe(false);
  });

  it("handles switch index correctly (offset by MAX_SKILLS)", () => {
    expect(isActionLegal({ kind: "switch", index: 0 }, [8], 8)).toBe(true);
  });
});
```

- [ ] **Step 2: 运行测试确认失败**

```bash
cd web
npm test
```
Expected: FAIL

- [ ] **Step 3: 实现 types.ts 和 client.ts**

`web/src/api/types.ts`:
```typescript
// 与后端 api/schemas.py 对齐

export type SpriteSnapshot = {
  id: string;
  name: string;
  types: string[];
  hp: number;
  hp_max: number;
  hp_ratio: number;
  energy: number;
  fainted: boolean;
  seen_skills: string[];
  stat_stages?: Record<string, number>;
  active_buffs?: Array<{ buff_id: string; polarity: string; layers: number }>;
};

export type SideSnapshot = {
  magic_points: number;
  active: SpriteSnapshot | null;
  bag: SpriteSnapshot[];
  positive_mark: { mark_id: string; polarity: string } | null;
  negative_mark: { mark_id: string; polarity: string } | null;
};

export type BattleSnapshot = {
  battle_id: string;
  turn: number;
  ended: boolean;
  winner: number | null;
  sides: [SideSnapshot, SideSnapshot];
  weather: string | null;
  weather_turns: number;
};

export type Action = {
  kind: "skill" | "switch";
  index: number;
};

export type WSMessage =
  | { type: "state"; state: BattleSnapshot; turn: number; state_hash: string }
  | { type: "event"; event: Record<string, unknown> }
  | { type: "action_request"; side: "p1" | "p2"; legal_actions: number[] }
  | { type: "battle_end"; winner: number | null }
  | { type: "pong" };

export type BattleCreated = {
  battle_id: string;
  config: {
    battle_id: string;
    side0_sprite_ids: string[];
    side1_sprite_ids: string[];
    seed: number;
  };
};

export type BattleCreateRequest = {
  side0_sprite_ids: string[];
  side1_sprite_ids: string[];
  seed?: number;
  side1_policy?: "random" | "rule" | "human";
};
```

`web/src/api/client.ts`:
```typescript
import { Action, BattleCreateRequest, BattleCreated, BattleSnapshot, WSMessage } from "./types";

const API_BASE = "/api";

// === REST ===

export async function createBattle(req: BattleCreateRequest): Promise<BattleCreated> {
  const r = await fetch(`${API_BASE}/battle/create`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(req),
  });
  if (!r.ok) throw new Error(`createBattle failed: ${r.status}`);
  return r.json();
}

export async function getBattle(battleId: string): Promise<BattleSnapshot> {
  const r = await fetch(`${API_BASE}/battle/${battleId}`);
  if (!r.ok) throw new Error(`getBattle failed: ${r.status}`);
  return r.json();
}

export async function getSprites(): Promise<Record<string, { name: string; types: string[] }>> {
  const r = await fetch(`${API_BASE}/data/sprites`);
  return r.json();
}

// === WebSocket ===

export class BattleWSClient {
  private ws: WebSocket | null = null;
  private listeners: { [type: string]: Array<(msg: WSMessage) => void> } = {};

  async connect(battleId: string, side: "p1" | "p2"): Promise<void> {
    const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
    const url = `${protocol}//${window.location.host}${API_BASE}/battle/${battleId}/stream?side=${side}`;
    this.ws = new WebSocket(url);
    return new Promise((resolve, reject) => {
      if (!this.ws) return reject(new Error("WebSocket creation failed"));
      this.ws.onopen = () => resolve();
      this.ws.onerror = (e) => reject(e);
      this.ws.onmessage = (event) => {
        try {
          const msg = parseWSMessage(event.data);
          (this.listeners[msg.type] || []).forEach((fn) => fn(msg));
        } catch (e) {
          console.error("WS parse error", e);
        }
      };
    });
  }

  on(type: string, handler: (msg: WSMessage) => void): void {
    (this.listeners[type] = this.listeners[type] || []).push(handler);
  }

  submitAction(action: Action): void {
    if (!this.ws) throw new Error("WS not connected");
    this.ws.send(encodeWSAction(action));
  }

  requestSync(): void {
    if (!this.ws) return;
    this.ws.send(JSON.stringify({ type: "sync_request" }));
  }

  ping(): void {
    if (!this.ws) return;
    this.ws.send(JSON.stringify({ type: "ping" }));
  }

  disconnect(): void {
    this.ws?.close();
    this.ws = null;
  }
}

// === 辅助函数 ===

export function parseWSMessage(raw: string): WSMessage {
  return JSON.parse(raw) as WSMessage;
}

export function encodeWSAction(action: Action): string {
  return JSON.stringify({ type: "action", action });
}

export function isActionLegal(action: Action, legalActions: number[], maxSkills: number = 8): boolean {
  const n = action.kind === "skill" ? action.index : maxSkills + action.index;
  return legalActions.includes(n);
}
```

- [ ] **Step 4: 运行测试确认通过**

```bash
npm test
```
Expected: 5 passed

- [ ] **Step 5: 提交**

```bash
cd ..
git add web/src/api/
git commit -m "feat(web): implement API types and REST/WS client"
```

---

## Phase 8: Zustand 状态管理

### Task 8: battleStore

**Files:**
- Create: `web/src/store/battleStore.ts`
- Test: `web/src/store/__tests__/battleStore.test.ts`

- [ ] **Step 1: 写失败测试**

`web/src/store/__tests__/battleStore.test.ts`:
```typescript
import { describe, it, expect, beforeEach } from "vitest";
import { useBattleStore } from "../battleStore";
import type { BattleSnapshot } from "../../api/types";

describe("battleStore", () => {
  beforeEach(() => {
    useBattleStore.getState().reset();
  });

  it("initializes with no battle", () => {
    const s = useBattleStore.getState();
    expect(s.battleId).toBeNull();
    expect(s.snapshot).toBeNull();
  });

  it("sets battle state", () => {
    const fake: BattleSnapshot = {
      battle_id: "b1", turn: 3, ended: false, winner: null,
      sides: [
        { magic_points: 4, active: null, bag: [], positive_mark: null, negative_mark: null },
        { magic_points: 3, active: null, bag: [], positive_mark: null, negative_mark: null },
      ],
      weather: null, weather_turns: 0,
    };
    useBattleStore.getState().setSnapshot(fake);
    expect(useBattleStore.getState().snapshot?.turn).toBe(3);
  });

  it("sets legal actions", () => {
    useBattleStore.getState().setLegalActions([0, 1, 2]);
    expect(useBattleStore.getState().legalActions).toEqual([0, 1, 2]);
  });

  it("sets waiting flag", () => {
    useBattleStore.getState().setWaiting(true);
    expect(useBattleStore.getState().waiting).toBe(true);
  });
});
```

- [ ] **Step 2: 运行测试确认失败**

```bash
cd web
npm test
```
Expected: FAIL

- [ ] **Step 3: 实现 battleStore.ts**

`web/src/store/battleStore.ts`:
```typescript
import { create } from "zustand";
import type { Action, BattleSnapshot } from "../api/types";

type BattleStore = {
  battleId: string | null;
  side: "p1" | "p2";
  snapshot: BattleSnapshot | null;
  legalActions: number[];
  waiting: boolean;  // true=等待对方动作
  ended: boolean;
  winner: number | null;
  log: string[];    // 战斗日志
  wsClient: import("../api/client").BattleWSClient | null;

  setBattle: (id: string, side: "p1" | "p2") => void;
  setSnapshot: (s: BattleSnapshot) => void;
  setLegalActions: (a: number[]) => void;
  setWaiting: (b: boolean) => void;
  setWsClient: (c: import("../api/client").BattleWSClient) => void;
  appendLog: (msg: string) => void;
  reset: () => void;
};

export const useBattleStore = create<BattleStore>((set, get) => ({
  battleId: null,
  side: "p1",
  snapshot: null,
  legalActions: [],
  waiting: false,
  ended: false,
  winner: null,
  log: [],
  wsClient: null,

  setBattle: (id, side) => set({ battleId: id, side, ended: false, log: [] }),
  setSnapshot: (s) => set({
    snapshot: s,
    ended: s.ended,
    winner: s.winner,
  }),
  setLegalActions: (a) => set({ legalActions: a, waiting: a.length === 0 }),
  setWaiting: (b) => set({ waiting: b }),
  setWsClient: (c) => set({ wsClient: c }),
  appendLog: (msg) => set({ log: [...get().log, msg] }),
  reset: () => set({
    battleId: null, snapshot: null, legalActions: [],
    waiting: false, ended: false, winner: null, log: [], wsClient: null,
  }),
}));
```

- [ ] **Step 4: 运行测试确认通过**

```bash
npm test
```
Expected: 4 passed

- [ ] **Step 5: 提交**

```bash
cd ..
git add web/src/store/
git commit -m "feat(web): implement Zustand battle store"
```

---

## Phase 9: UI 组件

### Task 9: 核心组件（BattleField / SpriteCard / MagicPoints）

**Files:**
- Create: `web/src/components/SpriteCard.tsx`
- Create: `web/src/components/MagicPoints.tsx`
- Create: `web/src/components/BattleField.tsx`
- Create: `web/src/components/TeamBench.tsx`
- Create: `web/src/components/BuffList.tsx`

> 这一步是 UI 展示，没有 TDD；后续通过手动测试与 vitest component 测试。

- [ ] **Step 1: 写 SpriteCard**

`web/src/components/SpriteCard.tsx`:
```typescript
import type { SpriteSnapshot } from "../api/types";

const TYPE_COLORS: Record<string, string> = {
  fire: "#ef4444", water: "#3b82f6", grass: "#22c55e",
  electric: "#eab308", dragon: "#7c3aed", normal: "#9ca3af",
  ice: "#06b6d4", poison: "#a855f7", bug: "#84cc16",
  martial: "#dc2626", wing: "#0ea5e9", cute: "#ec4899",
  ghost: "#6366f1", dark: "#1f2937", machine: "#64748b",
  illusion: "#f97316", light: "#fbbf24", ground: "#a16207",
};

export function SpriteCard({ sprite, side }: { sprite: SpriteSnapshot | null; side: "self" | "foe" }) {
  if (!sprite) {
    return <div className={`sprite-card empty ${side}`}>无精灵</div>;
  }
  const colorMain = TYPE_COLORS[sprite.types[0]] ?? "#666";
  const hpPct = Math.round(sprite.hp_ratio * 100);
  const energyPct = (sprite.energy / 10) * 100;
  return (
    <div className={`sprite-card ${side}`} style={{ borderColor: colorMain }}>
      <div className="sprite-name">{sprite.name}</div>
      <div className="sprite-types">
        {sprite.types.map((t) => (
          <span key={t} className="type-badge" style={{ background: TYPE_COLORS[t] ?? "#666" }}>{t}</span>
        ))}
      </div>
      <div className="hp-bar">
        <div className="hp-fill" style={{ width: `${hpPct}%` }} />
        <span>{sprite.hp}/{sprite.hp_max}</span>
      </div>
      <div className="energy-bar">
        <div className="energy-fill" style={{ width: `${energyPct}%` }} />
        <span>能量 {sprite.energy}/10</span>
      </div>
      {sprite.stat_stages && (
        <div className="stat-stages">
          {Object.entries(sprite.stat_stages).map(([k, v]) => (
            v !== 0 && <span key={k} className={v > 0 ? "stage-up" : "stage-down"}>
              {k} {v > 0 ? `+${v}` : v}
            </span>
          ))}
        </div>
      )}
      {sprite.fainted && <div className="fainted-overlay">力竭</div>}
    </div>
  );
}
```

- [ ] **Step 2: 写 MagicPoints / BuffList / TeamBench**

`web/src/components/MagicPoints.tsx`:
```typescript
export function MagicPoints({ mp, label }: { mp: number; label: string }) {
  return (
    <div className="magic-points">
      <span className="mp-label">{label}</span>
      <div className="mp-dots">
        {[0, 1, 2, 3].map((i) => (
          <div key={i} className={`mp-dot ${i < mp ? "active" : "depleted"}`} />
        ))}
      </div>
      <span className="mp-num">{mp}/4</span>
    </div>
  );
}
```

`web/src/components/BuffList.tsx`:
```typescript
import type { SpriteSnapshot, SideSnapshot } from "../api/types";

export function BuffList({ sprite, side }: { sprite: SpriteSnapshot | null; side: SideSnapshot }) {
  if (!sprite) return null;
  return (
    <div className="buff-list">
      {sprite.active_buffs?.map((b, i) => (
        <span key={i} className={`buff ${b.polarity}`}>
          {b.buff_id.replace("buf_", "")} ×{b.layers}
        </span>
      ))}
      {side.positive_mark && <span className="mark positive">{side.positive_mark.mark_id}</span>}
      {side.negative_mark && <span className="mark negative">{side.negative_mark.mark_id}</span>}
    </div>
  );
}
```

`web/src/components/TeamBench.tsx`:
```typescript
import type { SpriteSnapshot } from "../api/types";

export function TeamBench({ bag, activeIndex }: { bag: SpriteSnapshot[]; activeIndex: number }) {
  return (
    <div className="team-bench">
      {bag.map((s, i) => (
        <div key={i} className={`bench-slot ${i === activeIndex ? "active" : ""} ${s.fainted ? "fainted" : ""}`}>
          <span className="bench-name">{s.name}</span>
          <span className="bench-hp">{s.hp}/{s.hp_max}</span>
        </div>
      ))}
    </div>
  );
}
```

- [ ] **Step 3: 写 BattleField**

`web/src/components/BattleField.tsx`:
```typescript
import { useBattleStore } from "../store/battleStore";
import { SpriteCard } from "./SpriteCard";
import { MagicPoints } from "./MagicPoints";
import { BuffList } from "./BuffList";
import { TeamBench } from "./TeamBench";

export function BattleField() {
  const snapshot = useBattleStore((s) => s.snapshot);
  const side = useBattleStore((s) => s.side);
  if (!snapshot) return <div>no battle</div>;

  const myIdx = side === "p1" ? 0 : 1;
  const mySide = snapshot.sides[myIdx];
  const oppSide = snapshot.sides[1 - myIdx];

  return (
    <div className="battle-field">
      <div className="opp-row">
        <MagicPoints mp={oppSide.magic_points} label="对手魔力值" />
        <SpriteCard sprite={oppSide.active} side="foe" />
        <BuffList sprite={oppSide.active} side={oppSide} />
      </div>
      <div className="opp-bench">
        <TeamBench bag={oppSide.bag} activeIndex={-1 /* TODO: 从 server 知道 active_index */} />
      </div>
      <div className="weather-row">
        {snapshot.weather && <span>天气: {snapshot.weather}（{snapshot.weather_turns} 回合）</span>}
        <span>回合 {snapshot.turn}/50</span>
      </div>
      <div className="my-bench">
        <TeamBench bag={mySide.bag} activeIndex={-1} />
      </div>
      <div className="my-row">
        <MagicPoints mp={mySide.magic_points} label="我方魔力值" />
        <SpriteCard sprite={mySide.active} side="self" />
        <BuffList sprite={mySide.active} side={mySide} />
      </div>
    </div>
  );
}
```

- [ ] **Step 4: 验证 TypeScript 通过**

```bash
cd web && npm run lint && cd ..
```
Expected: 无错误。

- [ ] **Step 5: 提交**

```bash
git add web/src/components/
git commit -m "feat(web): implement SpriteCard/MagicPoints/BuffList/TeamBench/BattleField"
```

---

### Task 10: ActionBar 与 BattleLog + DebugPanel

**Files:**
- Create: `web/src/components/ActionBar.tsx`
- Create: `web/src/components/BattleLog.tsx`
- Create: `web/src/components/DebugPanel.tsx`

- [ ] **Step 1: 写 ActionBar**

`web/src/components/ActionBar.tsx`:
```typescript
import { useState, useEffect } from "react";
import { useBattleStore } from "../store/battleStore";
import { isActionLegal, type Action } from "../api/types";
import { getBattle } from "../api/client";

const MAX_SKILLS = 8;
const BAG_SIZE = 6;

export function ActionBar() {
  const snapshot = useBattleStore((s) => s.snapshot);
  const legalActions = useBattleStore((s) => s.legalActions);
  const waiting = useBattleStore((s) => s.waiting);
  const wsClient = useBattleStore((s) => s.wsClient);
  const appendLog = useBattleStore((s) => s.appendLog);
  const setWaiting = useBattleStore((s) => s.setWaiting);
  const [skillNames, setSkillNames] = useState<string[]>([]);

  // 加载技能名（从对手 active 的 seen_skills 推断 + 自己 active 的 learnable_skills）
  useEffect(() => {
    if (!snapshot) return;
    // 自己技能列表通过 fetch /api/data/sprites/{id} 拿
    const myActive = snapshot.sides[0].active || snapshot.sides[1].active;
    if (!myActive) return;
    // TODO: 真实拿名字需要查 sprite；简化为占位
    setSkillNames([]);
  }, [snapshot]);

  if (!snapshot || !wsClient) return null;

  const handleClick = (a: Action) => {
    if (!isActionLegal(a, legalActions, MAX_SKILLS)) return;
    wsClient.submitAction(a);
    setWaiting(true);
    appendLog(`提交动作: ${a.kind} ${a.index}`);
  };

  return (
    <div className="action-bar">
      <div className="skill-buttons">
        {Array.from({ length: MAX_SKILLS }).map((_, i) => {
          const n = i; // skill index = i
          const legal = legalActions.includes(n);
          return (
            <button
              key={i}
              disabled={!legal || waiting}
              onClick={() => handleClick({ kind: "skill", index: i })}
              className={`skill-btn ${legal ? "" : "disabled"}`}
            >
              技能 {i + 1}
            </button>
          );
        })}
      </div>
      <div className="switch-buttons">
        {Array.from({ length: BAG_SIZE }).map((_, i) => {
          const n = MAX_SKILLS + i;
          const legal = legalActions.includes(n);
          return (
            <button
              key={i}
              disabled={!legal || waiting}
              onClick={() => handleClick({ kind: "switch", index: i })}
              className={`switch-btn ${legal ? "" : "disabled"}`}
            >
              切 {i + 1}
            </button>
          );
        })}
      </div>
      {waiting && <div className="waiting-msg">等待对方...</div>}
    </div>
  );
}
```

- [ ] **Step 2: 写 BattleLog + DebugPanel**

`web/src/components/BattleLog.tsx`:
```typescript
import { useEffect, useRef } from "react";
import { useBattleStore } from "../store/battleStore";

export function BattleLog() {
  const log = useBattleStore((s) => s.log);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (ref.current) ref.current.scrollTop = ref.current.scrollHeight;
  }, [log]);

  return (
    <div className="battle-log" ref={ref}>
      {log.map((line, i) => (
        <div key={i} className="log-line">{line}</div>
      ))}
    </div>
  );
}
```

`web/src/components/DebugPanel.tsx`:
```typescript
import { useState } from "react";
import { useBattleStore } from "../store/battleStore";

export function DebugPanel() {
  const [open, setOpen] = useState(false);
  const snapshot = useBattleStore((s) => s.snapshot);
  if (!snapshot) return null;
  return (
    <div className="debug-panel">
      <button onClick={() => setOpen(!open)}>{open ? "隐藏调试" : "调试"}</button>
      {open && (
        <pre>{JSON.stringify(snapshot, null, 2)}</pre>
      )}
    </div>
  );
}
```

- [ ] **Step 3: 加 CSS（在 main.css 末尾追加）**

```css
.battle-field { display: grid; gap: 1rem; }
.opp-row, .my-row { display: flex; gap: 1rem; align-items: center; }
.opp-bench, .my-bench { display: flex; gap: 0.5rem; }
.bench-slot { padding: 0.25rem 0.5rem; background: #1e293b; border-radius: 4px; font-size: 0.85rem; }
.bench-slot.fainted { opacity: 0.4; text-decoration: line-through; }
.bench-slot.active { background: var(--primary); }
.sprite-card { padding: 1rem; border: 3px solid #475569; border-radius: 8px; min-width: 200px; position: relative; }
.sprite-card.empty { opacity: 0.3; }
.sprite-card .fainted-overlay { position: absolute; inset: 0; background: rgba(0,0,0,0.7); display: flex; align-items: center; justify-content: center; font-size: 1.5rem; }
.hp-bar, .energy-bar { position: relative; height: 1.5rem; background: #1e293b; border-radius: 4px; margin: 0.25rem 0; overflow: hidden; }
.hp-fill { background: linear-gradient(90deg, #ef4444, #22c55e); height: 100%; }
.energy-fill { background: linear-gradient(90deg, #4f46e5, #06b6d4); height: 100%; }
.hp-bar span, .energy-bar span { position: absolute; inset: 0; display: flex; align-items: center; justify-content: center; font-size: 0.85rem; }
.type-badge { padding: 0.1rem 0.4rem; border-radius: 4px; font-size: 0.75rem; margin-right: 0.25rem; }
.stat-stages { display: flex; gap: 0.5rem; flex-wrap: wrap; margin-top: 0.25rem; font-size: 0.75rem; }
.stage-up { color: #22c55e; }
.stage-down { color: #ef4444; }
.magic-points { display: flex; align-items: center; gap: 0.5rem; }
.mp-dots { display: flex; gap: 0.25rem; }
.mp-dot { width: 1rem; height: 1rem; border-radius: 50%; background: #1e293b; }
.mp-dot.active { background: #3b82f6; }
.mp-dot.depleted { background: #475569; }
.buff-list { display: flex; flex-wrap: wrap; gap: 0.25rem; }
.buff { padding: 0.1rem 0.4rem; border-radius: 4px; font-size: 0.75rem; }
.buff.buff { background: #16a34a; color: white; }
.buff.debuff { background: #dc2626; color: white; }
.mark.positive { background: #f59e0b; color: black; }
.mark.negative { background: #7c3aed; color: white; }
.action-bar { display: flex; gap: 0.5rem; padding: 1rem; background: #1e293b; border-radius: 8px; flex-wrap: wrap; }
.skill-buttons, .switch-buttons { display: flex; gap: 0.25rem; flex-wrap: wrap; }
.skill-btn, .switch-btn { padding: 0.5rem 1rem; border: none; border-radius: 4px; background: var(--primary); color: white; cursor: pointer; }
.skill-btn:disabled, .switch-btn:disabled { background: #475569; cursor: not-allowed; opacity: 0.5; }
.skill-btn.disabled, .switch-btn.disabled { background: #475569; }
.waiting-msg { color: #fbbf24; }
.battle-log { max-height: 200px; overflow-y: auto; background: #0f172a; padding: 0.5rem; border-radius: 4px; font-family: monospace; font-size: 0.85rem; }
.log-line { padding: 0.1rem 0; }
.debug-panel { margin-top: 1rem; }
.debug-panel pre { background: #1e293b; padding: 0.5rem; max-height: 400px; overflow: auto; font-size: 0.75rem; }
```

- [ ] **Step 4: 验证 lint**

```bash
cd web && npm run lint && cd ..
```

- [ ] **Step 5: 提交**

```bash
git add web/src/components/ActionBar.tsx web/src/components/BattleLog.tsx web/src/components/DebugPanel.tsx web/src/styles/main.css
git commit -m "feat(web): implement ActionBar/BattleLog/DebugPanel + styling"
```

---

## Phase 10: App 入口整合

### Task 11: 主 App 组件整合对战流程

**Files:**
- Modify: `web/src/App.tsx`
- Create: `web/src/components/JoinBattle.tsx`（创建/加入对战的入口表单）

- [ ] **Step 1: 写 JoinBattle 入口**

`web/src/components/JoinBattle.tsx`:
```typescript
import { useState } from "react";
import { createBattle, BattleWSClient } from "../api/client";
import { useBattleStore } from "../store/battleStore";
import { BattleField } from "./BattleField";
import { ActionBar } from "./ActionBar";
import { BattleLog } from "./BattleLog";
import { DebugPanel } from "./DebugPanel";

export function JoinBattle() {
  const [side0Team, setSide0Team] = useState("spr_ignis,spr_torrent,spr_verdant,spr_voltaic,spr_draco,spr_ignis");
  const [side1Team, setSide1Team] = useState("spr_draco,spr_voltaic,spr_torrent,spr_verdant,spr_ignis,spr_draco");
  const [side1Policy, setSide1Policy] = useState<"random" | "human">("random");
  const [error, setError] = useState<string | null>(null);

  const setBattle = useBattleStore((s) => s.setBattle);
  const setSnapshot = useBattleStore((s) => s.setSnapshot);
  const setLegalActions = useBattleStore((s) => s.setLegalActions);
  const setWsClient = useBattleStore((s) => s.setWsClient);
  const appendLog = useBattleStore((s) => s.appendLog);
  const battleId = useBattleStore((s) => s.battleId);

  const handleStart = async () => {
    setError(null);
    try {
      const s0 = side0Team.split(",").map((s) => s.trim()).slice(0, 6);
      const s1 = side1Team.split(",").map((s) => s.trim()).slice(0, 6);
      while (s0.length < 6) s0.push(s0[0]);
      while (s1.length < 6) s1.push(s1[0]);

      const created = await createBattle({
        side0_sprite_ids: s0,
        side1_sprite_ids: s1,
        seed: 42,
        side1_policy: side1Policy,
      });
      setBattle(created.battle_id, "p1");

      // 连 WS
      const ws = new BattleWSClient();
      await ws.connect(created.battle_id, "p1");
      ws.on("state", (msg: any) => {
        setSnapshot(msg.state);
        appendLog(`[回合 ${msg.turn}] state hash=${msg.state_hash}`);
      });
      ws.on("action_request", (msg: any) => {
        setLegalActions(msg.legal_actions);
        appendLog(`等待你行动（合法: ${msg.legal_actions.join(",")}）`);
      });
      ws.on("battle_end", (msg: any) => {
        appendLog(`对战结束！winner=${msg.winner}`);
      });
      setWsClient(ws);
    } catch (e: any) {
      setError(String(e));
    }
  };

  if (battleId) {
    return (
      <div className="game-view">
        <BattleField />
        <ActionBar />
        <BattleLog />
        <DebugPanel />
      </div>
    );
  }

  return (
    <div className="join-form">
      <h2>开始对战</h2>
      <label>
        我方队伍（逗号分隔 6 只精灵 id）:
        <input value={side0Team} onChange={(e) => setSide0Team(e.target.value)} style={{ width: "100%" }} />
      </label>
      <label>
        对方队伍:
        <input value={side1Team} onChange={(e) => setSide1Team(e.target.value)} style={{ width: "100%" }} />
      </label>
      <label>
        对方控制:
        <select value={side1Policy} onChange={(e) => setSide1Policy(e.target.value as any)}>
          <option value="random">随机 AI</option>
          <option value="human">人类（双方都由你操作，需开两个浏览器）</option>
        </select>
      </label>
      <button onClick={handleStart}>开始</button>
      {error && <div className="error">{error}</div>}
    </div>
  );
}
```

- [ ] **Step 2: 改写 App.tsx**

`web/src/App.tsx`:
```typescript
import { JoinBattle } from "./components/JoinBattle";

export default function App() {
  return (
    <div className="app">
      <h1>RKRL 对战环境</h1>
      <JoinBattle />
    </div>
  );
}
```

- [ ] **Step 3: 验证 lint**

```bash
cd web && npm run lint && cd ..
```

- [ ] **Step 4: 提交**

```bash
git add web/src/App.tsx web/src/components/JoinBattle.tsx
git commit -m "feat(web): integrate JoinBattle form and main game view"
```

---

## Phase 11: 端到端联调与文档

### Task 12: E2E 联调脚本与 README

**Files:**
- Create: `tests/api/test_e2e.py`
- Modify: `README.md`（加 Web UI 启动说明）

- [ ] **Step 1: 写 E2E 测试（FastAPI TestClient + 模拟 WS 双方）**

`tests/api/test_e2e.py`:
```python
"""端到端：创建对战 → 双方 WS 连接 → 交替提交动作直到结束。"""
import pytest
from fastapi.testclient import TestClient
from api.server import app


@pytest.fixture
def client():
    return TestClient(app)


def test_full_battle_via_ws(client):
    # 1. 创建对战
    create = client.post("/api/battle/create", json={
        "side0_sprite_ids": ["spr_ignis"] * 6,
        "side1_sprite_ids": ["spr_draco"] * 6,
        "seed": 42,
    }).json()
    bid = create["battle_id"]

    # 2. 双方连 WS
    with client.websocket_connect(f"/api/battle/{bid}/stream?side=p1") as ws1, \
         client.websocket_connect(f"/api/battle/{bid}/stream?side=p2") as ws2:
        # 都应收到初始 state + action_request
        for ws in (ws1, ws2):
            msg = ws.receive_json()
            assert msg["type"] == "state"
            msg2 = ws.receive_json()
            assert msg2["type"] == "action_request"
            assert len(msg2["legal_actions"]) > 0

        # 3. 双方交替提交动作直到结束
        for turn in range(60):
            # 拿 P1 合法动作（从最近 action_request）
            # 注意：每次提交后双方都会收到新 state + action_request
            ws1.send_json({"type": "action", "action": {"kind": "skill", "index": 3}})
            # P1 提交后，P2 也要提交（policy=human 时必须双方都提）
            ws2.send_json({"type": "action", "action": {"kind": "skill", "index": 3}})
            # 双方都收到 state
            for ws in (ws1, ws2):
                msg = ws.receive_json()
                assert msg["type"] in ("state", "event", "battle_end")
                if msg["type"] == "battle_end":
                    return  # 对战结束
            # 继续：下一次 action_request（可能合并到上面 state 后）
            try:
                for ws in (ws1, ws2):
                    msg = ws.receive_json()
                    if msg["type"] == "battle_end":
                        return
            except Exception:
                pass


def test_battle_with_random_ai_opponent(client):
    """side1_policy=random 模式：P1 单方提交即可。"""
    create = client.post("/api/battle/create", json={
        "side0_sprite_ids": ["spr_ignis"] * 6,
        "side1_sprite_ids": ["spr_draco"] * 6,
        "seed": 42,
        "side1_policy": "random",
    }).json()
    bid = create["battle_id"]

    with client.websocket_connect(f"/api/battle/{bid}/stream?side=p1") as ws:
        ws.receive_json()  # state
        action_req = ws.receive_json()
        assert action_req["type"] == "action_request"

        for turn in range(60):
            legal = action_req["legal_actions"]
            if not legal:
                break
            ws.send_json({"type": "action", "action": {"kind": "skill" if legal[0] < 8 else "switch",
                                                       "index": legal[0] if legal[0] < 8 else legal[0] - 8}})
            msg = ws.receive_json()
            if msg["type"] == "battle_end":
                return
            # 下一次 action_request
            action_req = ws.receive_json()
```

- [ ] **Step 2: 运行 E2E 测试**

```bash
pytest tests/api/test_e2e.py -v
```
Expected: 2 passed（如失败，调整 WS 消息流逻辑）

- [ ] **Step 3: 更新 README**

在 `README.md` 末尾追加：

```markdown

## Web UI（Plan 2）

### 启动后端

```bash
pip install -e ".[api]"
uvicorn api.server:app --reload --port 8000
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
3. 点"开始"
4. 用技能按钮 / 切换按钮 / 聚能按钮 操作
5. 灰色按钮 = 当前不可用（能量不足、力竭等）
6. 战斗日志显示事件流；调试面板可看完整 state JSON
```

- [ ] **Step 4: 提交**

```bash
git add tests/api/test_e2e.py README.md
git commit -m "test+docs: add E2E battle tests and Web UI usage docs"
```

---

### Task 13: 全量回归 + 打 tag

- [ ] **Step 1: Python 全量测试**

```bash
pytest -v
```
Expected: 全部通过（含 Plan 1 + Plan 2 的测试，应 100+ tests）

- [ ] **Step 2: TS 全量测试与 lint**

```bash
cd web && npm test && npm run lint && npm run build && cd ..
```
Expected: vitest 全过、tsc 无错、vite build 产出 dist/

- [ ] **Step 3: 手动 E2E（两个终端）**

终端 1：
```bash
uvicorn api.server:app --reload --port 8000
```
终端 2：
```bash
cd web && npm run dev
```
浏览器开 http://localhost:5173，开始对战，验证：
- 双方精灵显示正确
- HP/能量条变化
- 技能按钮灰显逻辑
- 战斗日志记录
- 力竭后魔力值扣减
- 50 回合或魔力值 0 后结束

- [ ] **Step 4: 打 tag**

```bash
git tag -a v0.2.0-web -m "Plan 2 完成：FastAPI 后端 + React Web UI"
```

- [ ] **Step 5: 确认完成度**

| 完成项 | 状态 |
|---|---|
| FastAPI server + 健康检查 | ✅ |
| Pydantic API schemas | ✅ |
| BattleRegistry（动作同步）| ✅ |
| REST 路由（battle/data）| ✅ |
| WebSocket 协议（state/event/action_request）| ✅ |
| Vite + React + TS 脚手架 | ✅ |
| API 类型与 REST/WS client | ✅ |
| Zustand store | ✅ |
| UI 组件（SpriteCard/MagicPoints/BuffList/TeamBench/BattleField）| ✅ |
| ActionBar + BattleLog + DebugPanel | ✅ |
| JoinBattle 入口 | ✅ |
| E2E 测试（双方 WS + 随机 AI）| ✅ |
| README Web UI 启动文档 | ✅ |

---

## Plan 2 Self-Review

**1. Spec 覆盖：**
- ✅ §4.6 Web API（REST + WS）→ Task 4-5
- ✅ §4.6 端点（create/get/stream/action/replay）→ Task 4-5（replay 路由未实现，记为后续）
- ✅ §4.6 WS 消息协议（state/event/action_request/battle_end/sync_request）→ Task 5
- ✅ §4.6 state_hash + sync_request 不一致检测 → Task 5 (make_state_msg 生成 hash)
- ✅ §4.7 TS 客户端（connect/onState/onActionRequest/submitAction/requestSync）→ Task 7
- ✅ §4.8 UI（主界面/行动栏/战斗日志/调试面板）→ Task 9-10

**2. 类型一致性：**
- ✅ `BattleSnapshot` 在前后端字段对齐（sides/turn/ended/winner）
- ✅ `WSMessage` 联合类型与后端 `make_state_msg/make_action_request/make_battle_end` 对齐
- ✅ `Action` 在前后端都是 `{kind: "skill"|"switch", index: number}`

**3. 占位符扫描：**
- replay 路由未实现（标记为后续 v0.3）
- TeamBench 的 activeIndex 暂用 -1 占位（snapshot 未提供 active_index，记为后续）
- sk_*_names 显示用占位（实施期可加 /api/data/skills/{id} 端点）

**4. 集成依赖：**
- 假定 Plan 1 已完成；所有调用点（`rkrl.core.battle.Battle`、`rkrl.env.observation.serialize_state`、`rkrl.loader.loader.load_all`）均已存在

---

## Plan 2 执行交接

Plan 已保存至 `docs/superpowers/plans/2026-07-09-web-service-and-ui.md`。

**执行选项：**

1. **Subagent-Driven（推荐）** - 每 Task 一个独立 subagent；前后端分两条线并行（Python 后端 / TS 前端）。

2. **Inline Execution** - 在当前会话按序执行。

**推荐选项 1**。13 个 Task 适合一次性 inline，但前后端分离时 subagent 并行更快。

执行 Plan 1 + Plan 2 之后，整个项目即可：
- `pip install -e ".[api,dev]"` + `uvicorn api.server:app --reload` 启动后端
- `cd web && npm install && npm run dev` 启动前端
- 浏览器玩 / 调试 / RL 训练全打通

