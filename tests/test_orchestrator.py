import importlib
import json
from pathlib import Path

orch = importlib.import_module("orchestrator.legacy_devin")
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


def test_experiment_verifier_accepts_heterogeneous_research_events(tmp_path):
    path = tmp_path / "EXPERIMENTS.jsonl"
    rows = [
        {"event": "alpha158_baseline", "timestamp": "2026-01-01T00:00:00+00:00", "validation_metrics": {}},
        {"event": "factor_trial", "timestamp": "2026-01-01T00:01:00+00:00", "metrics": {"rank_ic": 0.01}},
    ]
    path.write_text("".join(json.dumps(row) + "\n" for row in rows))
    assert verify_mod.verify(path)["ok"] is True


def test_legacy_devin_dry_run(capsys):
    code = orch.main(["--root", str(Path.cwd())])
    out = json.loads(capsys.readouterr().out)
    assert code == 0
    assert out["action"] in {"dry_run", "skipped"}
    if out["action"] == "dry_run":
        assert "/v3/organizations/" in out["endpoint"]
        assert "Loopagent" in out["payload"]["prompt"]


def test_spawn_prompt_prepends_autonomy_context(capsys):
    code = orch.main(["--root", str(Path.cwd())])
    out = json.loads(capsys.readouterr().out)
    assert code == 0
    prompt = out["payload"]["prompt"]
    assert prompt.startswith("AUTONOMY_POLICY.md:")
    assert prompt.index("AUTONOMY_POLICY.md:") < prompt.index("program.md:") < prompt.index("STATE.md:") < prompt.index("NEXT_HYPOTHESES.md:")
    assert orch.AUTONOMY_INSTRUCTION in prompt


def write_report(root: Path, *, dsr: float, pbo: float, sharpe: float = 1.0, fills: int = 1) -> None:
    report_dir = root / "04_nautilus_exec"
    report_dir.mkdir(parents=True)
    report = {
        "summary": {"best_sharpe": sharpe, "pbo": pbo, "dsr": dsr},
        "stress_cases": {
            orch.TWO_TICK_CASE: {
                "best": {"event_sharpe": sharpe, "fills": fills},
            }
        },
    }
    (report_dir / "execution_stress_report.json").write_text(json.dumps(report))


def write_trials(root: Path, count: int) -> None:
    rows = [
        {"experiment_id": f"trial-{idx}", "metrics": {"event_sharpe": 0.1}}
        for idx in range(count)
    ]
    (root / "EXPERIMENTS.jsonl").write_text("".join(json.dumps(row) + "\n" for row in rows))


def test_spawn_stops_after_all_gates_pass(tmp_path, capsys):
    write_report(tmp_path, dsr=0.95, pbo=0.30)
    write_trials(tmp_path, 1)
    code = orch.main(["--root", str(tmp_path), "--execute"])
    out = json.loads(capsys.readouterr().out)
    assert code == 0
    assert out["action"] == "skipped"
    assert out["reason"] == "all_gates_passed"


def test_spawn_stops_after_500_trials_without_pass(tmp_path, capsys):
    write_report(tmp_path, dsr=0.0, pbo=1.0)
    write_trials(tmp_path, 501)
    code = orch.main(["--root", str(tmp_path), "--execute"])
    out = json.loads(capsys.readouterr().out)
    assert code == 0
    assert out["action"] == "skipped"
    assert out["reason"] == "max_trials_exceeded"
    assert out["status"]["n_trials"] == 501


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
    assert automation["actions"][0]["session"]["bypass_approval"] is True


def test_auto_merge_is_head_commit_pinned_and_paper_only_guarded():
    workflow = Path(".github/workflows/loop_watchdog.yml").read_text(encoding="utf-8")
    assert "--match-head-commit" in workflow
    assert "github.event.pull_request.head.sha" in workflow
    assert "PAPER_ONLY = True" in workflow
    assert "vars.ENABLE_AUTO_MERGE == 'true'" in workflow


def test_cleanup_dry_run_only_reports(tmp_path):
    cache = tmp_path / "__pycache__"
    cache.mkdir()
    result = cleanup_mod.cleanup(tmp_path, dry_run=True)
    assert result["count"] == 1
    assert cache.exists()
