import pytest
import numpy as np
import gymnasium as gym
from rkrl.env.gym_env import RocoBattleEnv
from rkrl.env.action import ACTION_SPACE_SIZE


def make_env():
    from rkrl.loader.loader import load_all
    from pathlib import Path
    DATA_DIR = Path(__file__).parent.parent.parent / "rkrl" / "data"
    tc, sprites, abilities, skills = load_all(DATA_DIR)
    p1_team = ["spr_ignis"] * 6
    p2_team = ["spr_draco"] * 6
    return RocoBattleEnv(
        typechart=tc, abilities=abilities, skills=skills, sprites=sprites,
        side0_sprite_ids=p1_team, side1_sprite_ids=p2_team,
        side1_policy="random", seed=42,
    )


def test_env_follows_gym_api():
    env = make_env()
    obs, info = env.reset(seed=42)
    assert isinstance(obs, dict)
    assert "self" in obs
    assert "action_mask" in info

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
    for _ in range(200):
        if env.battle.state.ended:
            break
        mask = env.action_mask()
        legal = [i for i, m in enumerate(mask) if m]
        if not legal:
            break
        obs, reward, terminated, truncated, info = env.step(legal[0])
        env.battle.state.sides[0].magic_points = 0
        env.battle._check_termination()
        if terminated:
            break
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
    assert "action" in log[0] or "action_self" in log[0]
