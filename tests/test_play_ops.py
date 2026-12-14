"""PLAY_OPS (scripts/play.py): operators are written to ops.json with offline-mode UUIDs (CHANGELOG §55)."""
import importlib.util
import json
from pathlib import Path

spec = importlib.util.spec_from_file_location("play", Path(__file__).resolve().parent.parent / "scripts" / "play.py")
play = importlib.util.module_from_spec(spec)
spec.loader.exec_module(play)


def test_offline_uuid_matches_the_server():
    # CraftMindBot's UUID as the 1.21.1 server stored it (world/playerdata) in offline mode
    assert play.offline_uuid("CraftMindBot") == "2f008d7d-7ad4-330f-a8e7-ebde7bea7c66"


def test_write_ops_replaces_same_name_keeps_others(tmp_path):
    (tmp_path / "ops.json").write_text(json.dumps([
        {"uuid": "d6caf3de-f393-413f-ad3c-1f67b525b372", "name": "Steve", "level": 4},   # e.g. an online UUID
        {"uuid": "x", "name": "other", "level": 2}]))
    play.write_ops(tmp_path, ["steve"])
    ops = json.loads((tmp_path / "ops.json").read_text())
    assert [o["name"] for o in ops] == ["other", "steve"]
    assert ops[1]["uuid"] == play.offline_uuid("steve") and ops[1]["level"] == 4


def test_play_ops_reads_env(monkeypatch):
    monkeypatch.setenv("PLAY_OPS", "alice, bob,no spaces!,x")
    assert play.play_ops() == ["alice", "bob"]
