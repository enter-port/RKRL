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
    tc_path = d / "typechart.json"
    if tc_path.exists():
        tc_data = json.loads(tc_path.read_text(encoding="utf-8"))
        typechart = TypeChart(matrix=tc_data["matrix"])
    else:
        typechart = TypeChart(matrix={})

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
            if f.name.startswith("_"):
                continue  # 跳过 _index.json 等元文件
            sk = load_skill(f)
            skills[sk.id] = sk

    return typechart, sprites, abilities, skills
