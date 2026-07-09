"""对战创建/查询/动作。"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException

from api.battle_registry import get_registry
from api.schemas import (
    BattleCreateRequest, BattleCreated, BattleConfig, ActionRequest,
)
from rkrl.env.observation import serialize_state

router = APIRouter()


@router.post("/battle/create", response_model=BattleCreated)
async def create_battle(req: BattleCreateRequest) -> BattleCreated:
    reg = get_registry()
    session = reg.create_battle(
        side0_sprite_ids=req.side0_sprite_ids,
        side1_sprite_ids=req.side1_sprite_ids,
        side0_abilities=req.side0_abilities,
        side1_abilities=req.side1_abilities,
        side1_policy=req.side1_policy,
        seed=req.seed,
    )
    return BattleCreated(
        battle_id=session.battle_id,
        config=BattleConfig(
            battle_id=session.battle_id,
            side0_sprite_ids=req.side0_sprite_ids,
            side1_sprite_ids=req.side1_sprite_ids,
            seed=req.seed if req.seed is not None else 0,
        ),
    )


@router.get("/battle/{battle_id}")
async def get_battle(battle_id: str) -> dict:
    reg = get_registry()
    try:
        session = reg.get_battle(battle_id)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"battle {battle_id} not found")
    return _to_snapshot(battle_id, session)


@router.post("/battle/{battle_id}/action")
async def submit_action(battle_id: str, action: ActionRequest) -> dict:
    reg = get_registry()
    try:
        resolved = reg.submit_action(
            battle_id=battle_id, side=0,
            action_kind=action.kind, action_index=action.index,
        )
    except KeyError:
        raise HTTPException(status_code=404, detail="battle not found")
    except RuntimeError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {
        "resolved": resolved,
        "state": _to_snapshot(battle_id, reg.get_battle(battle_id)),
    }


def _to_snapshot(battle_id: str, session) -> dict:
    """把 BattleState 序列化为 BattleSnapshot 兼容的 dict。"""
    obs = serialize_state(session.battle, perspective=0)
    obs_p1 = serialize_state(session.battle, perspective=1)
    return {
        "battle_id": battle_id,
        "turn": session.battle.state.turn,
        "ended": session.battle.state.ended,
        "winner": session.battle.state.winner,
        "sides": [obs["self"], obs_p1["self"]],
        "weather": session.battle.state.weather,
        "weather_turns": session.battle.state.weather_turns,
    }
