import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RD_LOOP_PATH = ROOT / "02_qlib_rd_loop" / "rd_loop.py"
spec = importlib.util.spec_from_file_location("rd_loop", RD_LOOP_PATH)
rd_loop = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rd_loop)

sys.path.insert(0, str(ROOT / "02_qlib_rd_loop"))
from evolved_factors import deterministic_factor_round  # noqa: E402


def test_deterministic_factor_rounds_are_repeatable_and_unique():
    first_a = deterministic_factor_round(1)
    first_b = deterministic_factor_round(1)
    second = deterministic_factor_round(2)
    assert first_a == first_b
    assert len(first_a) == 10
    assert len(second) == 10
    combined = first_a + second
    assert len({x.name for x in combined}) == 20
    assert len({x.expression for x in combined}) == 20
    assert {x.round_hint for x in first_a} == {1}
    assert {x.round_hint for x in second} == {2}
    assert all(not rd_loop.leakage_scan(x.expression) for x in combined)
    assert all("programmatic deterministic expression mutation" in x.source for x in combined)


def test_researcher_provider_none_uses_zero_cost_mutations_without_network(tmp_path, monkeypatch):
    def fail_network(self):
        raise AssertionError("deterministic provider must not query arXiv")

    monkeypatch.setattr(rd_loop.ResearcherAgent, "seek_publications", fail_network)
    researcher = rd_loop.ResearcherAgent(tmp_path, llm_provider="none")
    proposals, rationale = researcher.propose(3, [])
    assert len(proposals) == 10
    assert rationale["proposal_source"] == "deterministic_programmatic_mutations"
    assert rationale["llm_provider_requested"] == "none"
    assert rationale["fallback_reason"] is None


def test_llm_provider_api_failure_falls_back_deterministically(tmp_path, monkeypatch):
    monkeypatch.setattr(rd_loop, "_provider_completion", lambda provider, prompt: (_ for _ in ()).throw(RuntimeError("offline")))
    researcher = rd_loop.ResearcherAgent(tmp_path, llm_provider="openai")
    proposals, rationale = researcher.propose(1, [])
    assert len(proposals) == 10
    assert rationale["proposal_source"] == "deterministic_programmatic_mutations_fallback"
    assert "offline" in rationale["fallback_reason"]


def test_llm_response_parser_accepts_valid_json_and_blocks_negative_lag(monkeypatch):
    rows = [
        {
            "name": f"test_factor_{i}",
            "expression": "($close/Ref($close,5))-1",
            "hypothesis": "test hypothesis",
            "family": "test",
            "source": "unit test",
        }
        for i in range(10)
    ]
    monkeypatch.setattr(rd_loop, "_provider_completion", lambda provider, prompt: json.dumps(rows))
    specs = rd_loop.llm_factor_proposals("openai", 1, [])
    assert len(specs) == 10
    assert specs[0].round_hint == 1

    prior = [{"factor": {"name": "test_factor_0"}}]
    specs = rd_loop.llm_factor_proposals("openai", 2, prior)
    assert specs[0].name != "test_factor_0"
    assert specs[0].name.startswith("test_factor_0_r2_")

    bad = dict(rows[0], expression="Mean(Ref($close,-1),5)")
    monkeypatch.setattr(rd_loop, "_provider_completion", lambda provider, prompt: json.dumps([bad] * 10))
    try:
        rd_loop.llm_factor_proposals("openai", 1, [])
    except ValueError as exc:
        assert "leakage" in str(exc)
    else:
        raise AssertionError("nested negative-lag LLM proposal was not rejected")

    malicious = dict(rows[0], expression="__import__('os').system('id')")
    monkeypatch.setattr(rd_loop, "_provider_completion", lambda provider, prompt: json.dumps([malicious] * 10))
    try:
        rd_loop.llm_factor_proposals("openai", 1, [])
    except ValueError as exc:
        assert "leakage" in str(exc)
    else:
        raise AssertionError("Python-like LLM proposal was not rejected")


def test_cli_flags_parse_headless_orchestrator_invocation(monkeypatch):
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "rd_loop.py",
            "--rounds",
            "7",
            "--llm-provider",
            "none",
            "--output-signals",
            "artifacts/future_signals.parquet",
            "--skip-baseline",
            "--skip-final",
            "--no-auto-git",
        ],
    )
    args = rd_loop.parse_args()
    assert args.rounds == 7
    assert args.llm_provider == "none"
    assert args.output_signals == Path("artifacts/future_signals.parquet")
    assert args.skip_baseline
    assert args.skip_final
    assert args.no_auto_git
    assert rd_loop.resolve_repo_path(args.output_signals) == rd_loop.ROOT / "artifacts/future_signals.parquet"


def test_evolution_leaderboard_update_preserves_frozen_model_metadata(tmp_path, monkeypatch):
    results = tmp_path / "results"
    results.mkdir()
    board = results / "factors_leaderboard.json"
    final_model = {"validation_metrics": {"ensemble": {"rank_ic": 0.016}}, "validation_remediation": [{"iteration": 1}]}
    board.write_text(json.dumps({"final_model": final_model, "baseline": {"event": "alpha158_baseline"}}), encoding="utf-8")
    monkeypatch.setattr(rd_loop, "RESULTS_DIR", results)
    monkeypatch.setattr(rd_loop, "LEADERBOARD_PATH", board)
    written = rd_loop.update_leaderboard([], [{"round": 1, "trials": 10}])
    assert written["final_model"] == final_model
    assert written["baseline"]["event"] == "alpha158_baseline"


def test_production_spec_export_contains_frozen_contract(tmp_path):
    final = {
        "session": "unit-test",
        "methodology_version": rd_loop.METHODOLOGY_VERSION,
        "timestamp": "2026-01-01T00:00:00+00:00",
        "pruned_feature_count": 2,
        "pruned_features": ["HIGH0", "LOW0"],
        "kept_factor_names": [],
        "temporal_governance": {"validation_end_effective": "2024-11-26", "final_fit_cutoff": "2024-11-27"},
        "validation_metrics": {"ensemble_orientation_sign": 1.0, "rolling_fit_log": [], "ensemble": {"rank_ic": 0.01}},
        "holdout_signal_metrics": {"ensemble": {"rank_ic": 0.02}},
        "backtest": {"sharpe_net": 0.5},
        "final_fit": {},
    }
    out = tmp_path / "production_model_spec.json"
    spec = rd_loop.export_production_model_spec(final, output_path=out, signals_path=tmp_path / "signals.parquet")
    assert out.exists()
    assert spec["features"]["feature_names"] == ["HIGH0", "LOW0"]
    assert spec["model_config"]["ridge_alpha"] == 10.0
    assert spec["model_config"]["ensemble"]["lightgbm_weight"] == 0.65
    assert spec["rolling_validation_protocol"]["label_embargo_sessions_before_prediction_cutoff"] == 2
    assert spec["final_fit"]["purged_fit_cutoff"] == "2024-11-27"

    relative = rd_loop.resolve_recorded_artifact_path("artifacts/02_qlib_rd_loop/custom_signals.parquet")
    assert relative == rd_loop.ROOT / "artifacts/02_qlib_rd_loop/custom_signals.parquet"


def test_recorded_absolute_artifact_remaps_only_when_candidate_exists(tmp_path, monkeypatch):
    loop = tmp_path / "02_qlib_rd_loop"
    candidate = loop / "results" / "custom_signals.parquet"
    candidate.parent.mkdir(parents=True)
    candidate.write_bytes(b"signals")
    monkeypatch.setattr(rd_loop, "ROOT", tmp_path)
    monkeypatch.setattr(rd_loop, "LOOP_DIR", loop)
    resolved = rd_loop.resolve_recorded_artifact_path(r"C:\other-checkout\Loopagent\02_qlib_rd_loop\results\custom_signals.parquet")
    assert resolved == candidate
    missing = rd_loop.resolve_recorded_artifact_path(r"C:\other-checkout\Loopagent\02_qlib_rd_loop\results\missing.parquet")
    assert missing == Path(r"C:\other-checkout\Loopagent\02_qlib_rd_loop\results\missing.parquet")
