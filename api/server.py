"""FastAPI 入口。"""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from rkrl import __version__


def create_app() -> FastAPI:
    app = FastAPI(title="RKRL Battle API", version=__version__)

    # CORS（开发环境允许 localhost）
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

    # 注册路由（后续 Task 实现）
    try:
        from api.routes import battle, data, replay
        app.include_router(battle.router, prefix="/api")
        app.include_router(data.router, prefix="/api")
        app.include_router(replay.router, prefix="/api")
    except ImportError:
        # 路由模块尚未实现
        pass

    return app


app = create_app()


def main():
    """本地启动：uvicorn api.server:app --reload --port 8000"""
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)


if __name__ == "__main__":
    main()
