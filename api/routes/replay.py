"""回放查询（v1 stub）。"""
from __future__ import annotations

from fastapi import APIRouter

router = APIRouter()


@router.get("/replay/{battle_id}")
async def get_replay(battle_id: str) -> dict:
    """v1 stub：返回空 events。"""
    return {"battle_id": battle_id, "events": []}
