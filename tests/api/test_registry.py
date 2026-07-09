import pytest
from api.battle_registry import BattleRegistry, BattleSession, reset_registry


@pytest.fixture
def registry():
    reset_registry()
    reg = BattleRegistry()
    yield reg
    reset_registry()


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
    gather_idx = len(session.battle.state.sides[0].active.sprite.learnable_skills)
    done = registry.submit_action(session.battle_id, side=0, action_kind="skill", action_index=gather_idx)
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
