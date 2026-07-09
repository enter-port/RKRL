"""Gymnasium Env 包装：以 side0 视角训练，side1 由 policy 控制。"""
from __future__ import annotations

import random
from typing import Any, Literal, Callable, Union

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
        side1_policy: Union[Literal["random", "rule"], Callable] = "random",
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
            side = self.battle.state.sides[1]
            for i, sprite in enumerate(side.bag):
                if not sprite.fainted and i != side.active_index:
                    return SwitchAction(side=1, target_index=i)
            return SwitchAction(side=1, target_index=0)
        if callable(self.side1_policy) and not isinstance(self.side1_policy, str):
            return self.side1_policy(self.battle.state, side1_mask)
        # 'random' or 'rule'（v1 简化）
        choice_idx = int(self._np_random.integers(0, len(legal)))
        n = legal[choice_idx]
        if n < config.MAX_SKILLS_PER_SPRITE:
            return SkillAction(side=1, skill_index=n)
        return SwitchAction(side=1, target_index=n - config.MAX_SKILLS_PER_SPRITE)

    def _auto_replace_fainted(self):
        """力竭后自动补位（双方）。"""
        for side_idx in (0, 1):
            side = self.battle.state.sides[side_idx]
            if side.active.fainted and side.has_alive_sprite():
                for i, sprite in enumerate(side.bag):
                    if not sprite.fainted and i != side.active_index:
                        self.battle.forced_replace(side_idx=side_idx, target_index=i)
                        break
                self.battle._check_termination()
