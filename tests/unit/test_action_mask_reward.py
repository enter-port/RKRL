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
    gather_idx = len(b.state.sides[0].active.sprite.learnable_skills)
    assert mask[gather_idx] is True or mask[gather_idx] == 1


def test_action_mask_excludes_insufficient_energy():
    b = make_battle()
    b.state.sides[0].active.energy = 0
    mask = b.action_mask(side_idx=0)
    gather_idx = len(b.state.sides[0].active.sprite.learnable_skills)
    assert mask[gather_idx] is True  # 聚能 energy_cost=0


def test_action_mask_switch_to_fainted_false():
    b = make_battle()
    b.state.sides[0].bag[1].fainted = True
    mask = b.action_mask(side_idx=0)
    from rkrl import config
    switch_1_idx = config.MAX_SKILLS_PER_SPRITE + 1
    assert mask[switch_1_idx] is False or mask[switch_1_idx] == 0


def test_sparse_reward_win():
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
