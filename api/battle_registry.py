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
    side0_action: dict | None = None
    side1_action: dict | None = None
    side1_policy: Literal["random", "rule", "human"] = "human"
    event_buffer: list[dict] = field(default_factory=list)


class BattleRegistry:
    def __init__(self, data_dir: Path | str | None = None):
        if data_dir is None:
            # 默认从仓库根的 rkrl/data 加载
            data_dir = Path(__file__).parent.parent / "rkrl" / "data"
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
        if (session.side1_policy != "human"
                and session.side0_action is not None
                and session.side1_action is None):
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
            side = session.battle.state.sides[1]
            for i, sprite in enumerate(side.bag):
                if not sprite.fainted and i != side.active_index:
                    return {"kind": "switch", "index": i}
            return {"kind": "switch", "index": 0}
        n = random.choice(legal)
        if n < 8:
            return {"kind": "skill", "index": n}
        return {"kind": "switch", "index": n - 8}

    def _resolve_turn(self, session: BattleSession) -> None:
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

        session.side0_action = None
        session.side1_action = None

    def remove_battle(self, battle_id: str) -> None:
        self._sessions.pop(battle_id, None)


_REGISTRY_SINGLETON: BattleRegistry | None = None


def get_registry() -> BattleRegistry:
    global _REGISTRY_SINGLETON
    if _REGISTRY_SINGLETON is None:
        _REGISTRY_SINGLETON = BattleRegistry()
    return _REGISTRY_SINGLETON


def reset_registry() -> None:
    """测试用：清空单例。"""
    global _REGISTRY_SINGLETON
    _REGISTRY_SINGLETON = None
