"""WS 连接管理：每场对战一个 manager，跟踪双方 WS 客户端。"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from fastapi import WebSocket


@dataclass
class WSConnection:
    """单个 WS 客户端封装。"""
    side: str  # "p1" / "p2"
    websocket: WebSocket

    async def send(self, msg: dict) -> None:
        await self.websocket.send_json(msg)


@dataclass
class BattleWSManager:
    """一场对战的 WS 客户端管理。"""
    connections: dict[str, WSConnection] = field(default_factory=dict)

    def add(self, side: str, conn: WSConnection) -> None:
        self.connections[side] = conn

    def remove(self, side: str) -> None:
        self.connections.pop(side, None)

    async def broadcast(self, msg: dict) -> None:
        for conn in self.connections.values():
            await conn.send(msg)

    async def send_to(self, side: str, msg: dict) -> None:
        if side in self.connections:
            await self.connections[side].send(msg)


# 全局：battle_id → manager
_MANAGERS: dict[str, BattleWSManager] = {}


def get_manager(battle_id: str) -> BattleWSManager:
    if battle_id not in _MANAGERS:
        _MANAGERS[battle_id] = BattleWSManager()
    return _MANAGERS[battle_id]


def remove_manager(battle_id: str) -> None:
    _MANAGERS.pop(battle_id, None)
