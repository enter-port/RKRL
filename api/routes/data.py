"""数据浏览。"""
from __future__ import annotations

import json
from pathlib import Path

from fastapi import APIRouter, HTTPException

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
    """返回所有技能的摘要（不含 effects，避免 payload 过大）。"""
    reg = get_registry()
    return {sid: {"name": s.name, "skill_type": s.skill_type,
                  "damage_class": s.damage_class, "tactic_class": s.tactic_class,
                  "power": s.power, "energy_cost": s.energy_cost,
                  "can_counter": s.can_counter, "priority": s.priority}
            for sid, s in reg._skills.items()}


@router.get("/data/skills/{skill_id}")
async def get_skill(skill_id: str) -> dict:
    """返回单个技能的完整数据，包括 _description（从原始 JSON 读）。"""
    reg = get_registry()
    if skill_id not in reg._skills:
        raise HTTPException(status_code=404)
    s = reg._skills[skill_id]
    raw_path = reg.data_dir / "skills" / f"{skill_id}.json"
    description = ""
    source_spirit = ""
    if raw_path.exists():
        raw = json.loads(raw_path.read_text(encoding="utf-8"))
        description = raw.get("_description", "")
        source_spirit = raw.get("_source_spirit", "")
    return {
        "id": s.id, "name": s.name, "skill_type": s.skill_type,
        "damage_class": s.damage_class, "tactic_class": s.tactic_class,
        "power": s.power, "energy_cost": s.energy_cost, "hp_cost": s.hp_cost,
        "priority": s.priority, "can_counter": s.can_counter, "combo_tag": s.combo_tag,
        "effects": [
            {"hook": e.hook, "handler_ref": e.handler_ref, "params": e.params}
            for e in s.effects
        ],
        "description": description,
        "source_spirit": source_spirit,
    }
