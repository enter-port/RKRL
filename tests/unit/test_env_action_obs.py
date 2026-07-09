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
