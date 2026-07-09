"""黄金回放：固定 seed + 固定动作序列 → 完全相同的 state。
防止重构破坏行为。
"""
import json
from pathlib import Path

from rkrl.loader.loader import load_all
from rkrl.core.battle import Battle
from rkrl.core.action import SkillAction


DATA_DIR = Path(__file__).parent.parent.parent / "rkrl" / "data"
FIXTURE = Path(__file__).parent.parent / "fixtures" / "golden_replay_seed42.json"


def test_golden_replay_seed42():
    """跑同样 seed + 同样聚能动作序列 → state 与 fixture 完全一致。"""
    expected = json.loads(FIXTURE.read_text(encoding="utf-8"))

    tc, sprites, abilities, skills = load_all(DATA_DIR)
    b = Battle(
        typechart=tc, abilities=abilities, skills=skills,
        side0_sprites=[sprites["spr_ignis"]] * 6,
        side1_sprites=[sprites["spr_draco"]] * 6,
        seed=42,
    )
    actual = []
    for turn in range(20):
        if b.state.ended:
            break
        g0 = len(b.state.sides[0].active.sprite.learnable_skills)
        g1 = len(b.state.sides[1].active.sprite.learnable_skills)
        b.resolve_turn([
            SkillAction(side=0, skill_index=g0),
            SkillAction(side=1, skill_index=g1),
        ])
        actual.append({
            "turn": b.state.turn,
            "p0_mp": b.state.sides[0].magic_points,
            "p1_mp": b.state.sides[1].magic_points,
            "p0_hp": b.state.sides[0].active.hp,
            "p1_hp": b.state.sides[1].active.hp,
        })
    assert actual == expected
