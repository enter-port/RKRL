"""FastAPI 入口。"""
from __future__ import annotations

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Query
from fastapi.middleware.cors import CORSMiddleware

from rkrl import __version__


def create_app() -> FastAPI:
    app = FastAPI(title="RKRL Battle API", version=__version__)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/")
    async def root():
        return {"name": "RKRL Battle API", "version": __version__}

    @app.get("/health")
    async def health():
        return {"status": "ok"}

    # 注册 REST 路由
    from api.routes import battle, data, replay
    app.include_router(battle.router, prefix="/api")
    app.include_router(data.router, prefix="/api")
    app.include_router(replay.router, prefix="/api")

    # WebSocket 端点
    from api.battle_registry import get_registry
    from api.ws.manager import get_manager, WSConnection
    from api.ws.protocol import (
        make_state_msg, make_action_request, make_battle_end,
    )
    from rkrl.env.observation import serialize_state

    @app.websocket("/api/battle/{battle_id}/stream")
    async def battle_ws(websocket: WebSocket, battle_id: str,
                        side: str = Query(default="p1")):
        await websocket.accept()
        reg = get_registry()
        try:
            session = reg.get_battle(battle_id)
        except KeyError:
            await websocket.send_json({"type": "battle_end", "winner": None,
                                       "error": "battle not found"})
            await websocket.close()
            return

        if side not in ("p1", "p2"):
            await websocket.send_json({"type": "battle_end", "winner": None,
                                       "error": "side must be p1 or p2"})
            await websocket.close()
            return

        side_int = 0 if side == "p1" else 1
        mgr = get_manager(battle_id)
        conn = WSConnection(side=side, websocket=websocket)
        mgr.add(side, conn)

        try:
            # 推送初始 state
            state = _build_ws_state(session, side_int)
            await websocket.send_json(make_state_msg(state, session.battle.state.turn))
            # 推送 action_request
            mask = session.battle.action_mask(side_idx=side_int)
            legal = [i for i, m in enumerate(mask) if m]
            await websocket.send_json(make_action_request(side=side, legal_actions=legal))

            while True:
                msg = await websocket.receive_json()
                if msg.get("type") == "ping":
                    await websocket.send_json({"type": "pong"})
                    continue
                if msg.get("type") == "sync_request":
                    state = _build_ws_state(session, side_int)
                    await websocket.send_json(make_state_msg(state, session.battle.state.turn))
                    continue
                if msg.get("type") == "action":
                    action = msg.get("action", {})
                    try:
                        resolved = reg.submit_action(
                            battle_id=battle_id, side=side_int,
                            action_kind=action.get("kind", "skill"),
                            action_index=action.get("index", 0),
                        )
                    except RuntimeError as e:
                        await websocket.send_json({"type": "event",
                                                   "event": {"error": str(e)}})
                        continue
                    if resolved:
                        # 广播新 state 给所有连接
                        for s_int, s_str in [(0, "p1"), (1, "p2")]:
                            s_state = _build_ws_state(session, s_int)
                            s_mask = session.battle.action_mask(side_idx=s_int)
                            s_legal = [i for i, m in enumerate(s_mask) if m]
                            await mgr.send_to(s_str, make_state_msg(s_state, session.battle.state.turn))
                            if not session.battle.state.ended:
                                await mgr.send_to(s_str, make_action_request(side=s_str, legal_actions=s_legal))
                        if session.battle.state.ended:
                            await mgr.broadcast(make_battle_end(session.battle.state.winner))
        except WebSocketDisconnect:
            pass
        finally:
            mgr.remove(side)

    def _build_ws_state(session, side_int: int) -> dict:
        return serialize_state(session.battle, perspective=side_int)

    return app


app = create_app()


def main():
    """本地启动：uvicorn api.server:app --reload --port 8000"""
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)


if __name__ == "__main__":
    main()
