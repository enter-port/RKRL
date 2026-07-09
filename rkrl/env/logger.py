"""Transition log：记录每步 (state_before, action_self, action_opp, reward, state_after, done)。"""
from __future__ import annotations

from typing import Any


class TransitionLogger:
    def __init__(self):
        self._transitions: list[dict] = []

    def log(self, transition: dict) -> None:
        self._transitions.append(transition)

    def get_all(self) -> list[dict]:
        return self._transitions

    def clear(self) -> None:
        self._transitions.clear()
