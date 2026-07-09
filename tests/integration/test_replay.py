import pytest
import json
import tempfile
from pathlib import Path
from rkrl.tools.replay import load_log, print_transition


def test_load_log(tmp_path):
    log_file = tmp_path / "battle.jsonl"
    log_file.write_text(
        json.dumps({"turn": 0, "event": "x"}) + "\n" +
        json.dumps({"turn": 1, "event": "y"}) + "\n",
        encoding="utf-8",
    )
    entries = load_log(log_file)
    assert len(entries) == 2
    assert entries[0]["turn"] == 0


def test_print_transition_does_not_crash(capsys):
    entry = {"turn": 0, "action_self": 3, "reward": 0.0, "done": False}
    print_transition(entry)
    out = capsys.readouterr().out
    assert "turn" in out.lower() or "0" in out
