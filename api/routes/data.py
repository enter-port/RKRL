"""数据浏览。"""
from __future__ import annotations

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
    reg = get_registry()
    return {sid: {"name": s.name, "skill_type": s.skill_type,
                  "damage_class": s.damage_class, "tactic_class": s.tactic_class,
                  "power": s.power, "energy_cost": s.energy_cost}
            for sid, s in reg._skills.items()}
