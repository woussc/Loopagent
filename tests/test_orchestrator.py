import importlib
import json
from pathlib import Path

orch = importlib.import_module("orchestrator.spawn_next_session")
verify_mod = importlib.import_module("orchestrator.verify_experiments")
cleanup_mod = importlib.import_module("orchestrator.cleanup_artifacts")


def test_experiment_verifier_accepts_valid_rows(tmp_path):
    path = tmp_path / "EXPERIMENTS.jsonl"
    row = {
        "experiment_id": "x",
        "module": "04_nautilus_exec",
        "timestamp_utc": "2026-01-01T00:00:00+00:00",
        "case": "0_tick_baseline",
        "iteration": 1,
        "params": {},
        "metrics": {"event_sharpe": 1.0},
        "no_leakage_checks": {"vectorized_weights_shifted_one_bar": True},
    }
    path.write_text(json.dumps(row) + "\n")
    result = verify_mod.verify(path)
    assert result["ok"] is True
    assert result["rows"] == 1


def test_experiment_verifier_rejects_bad_jsonl(tmp_path):
    path = tmp_path / "EXPERIMENTS.jsonl"
    path.write_text("not-json\n")
    assert verify_mod.verify(path)["ok"] is False


def test_spawn_next_session_dry_run(capsys):
    code = orch.main(["--root", str(Path.cwd())])
    out = json.loads(capsys.readouterr().out)
    assert code == 0
    assert out["action"] in {"dry_run", "skipped"}
    if out["action"] == "dry_run":
        assert "/v3/organizations/" in out["endpoint"]
        assert "Loopagent" in out["payload"]["prompt"]


def test_automation_config_is_rrule_start_session():
    cfg = orch.load_automation_config()
    automation = cfg["automation"]
    trigger = automation["triggers"][0]
    assert trigger["event_type"] == "schedule:recurring"
    condition = trigger["conditions"]["any"][0]["all"][0]
    assert condition["field"] == "rrule"
    assert condition["operator"] == "recurrence"
    assert condition["value"].startswith("FREQ=WEEKLY")
    assert automation["actions"][0]["type"] == "start_session"


def test_cleanup_dry_run_only_reports(tmp_path):
    cache = tmp_path / "__pycache__"
    cache.mkdir()
    result = cleanup_mod.cleanup(tmp_path, dry_run=True)
    assert result["count"] == 1
    assert cache.exists()
