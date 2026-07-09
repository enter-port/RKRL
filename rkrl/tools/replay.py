"""对局回放工具：从 JSONL log 步进查看。"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def load_log(path: Path | str) -> list[dict]:
    """加载 JSONL log 文件。"""
    p = Path(path)
    entries = []
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        entries.append(json.loads(line))
    return entries


def print_transition(entry: dict) -> None:
    """打印一条 transition 摘要。"""
    turn = entry.get("turn", "?")
    action_self = entry.get("action_self", "?")
    action_opp = entry.get("action_opp", "?")
    reward = entry.get("reward", 0.0)
    done = entry.get("done", False)
    print(f"[turn={turn}] self={action_self} opp={action_opp} reward={reward:.3f} done={done}")


def replay_log(path: Path | str) -> None:
    """逐条打印 log。"""
    entries = load_log(path)
    for entry in entries:
        print_transition(entry)
