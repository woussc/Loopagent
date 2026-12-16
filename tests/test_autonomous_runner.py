import importlib
import json
from pathlib import Path

runner = importlib.import_module("orchestrator.autonomous_runner")


def test_evolve_block_roundtrip():
    text = Path("01_autoresearch_vector/strategy_candidate.py").read_text(encoding="utf-8")
    block = runner.extract_block(text)
    params = runner.validate_params(runner.parse_constant_block(block))
    rendered = runner.render_block(params)
    updated = runner.replace_block(text, rendered)
    assert runner.validate_params(runner.parse_constant_block(runner.extract_block(updated))) == params


def test_rule_based_dry_run_is_zero_cost(monkeypatch):
    monkeypatch.setattr(
        runner,
        "hard_stop_status",
        lambda metrics, n_trials: {"stop_spawning": False, "stop_reason": None, "n_trials": 18},
    )
    result = runner.run_once(Path.cwd(), execute=False, rows=30, provider="rule_based")
    assert result["action"] == "dry_run"
    assert result["provider"] == "rule_based"
    assert result["proposal_source"] == "rule_based"
    assert 5 <= result["params"]["lookback"] <= 60


def test_rule_based_candidate_rotates_as_trials_accumulate():
    current = {"mutation_index": 1}
    first = runner.rule_based_params(current, 18)
    second = runner.rule_based_params(current, 27)
    comparable_first = {k: v for k, v in first.items() if k != "mutation_index"}
    comparable_second = {k: v for k, v in second.items() if k != "mutation_index"}
    assert comparable_first != comparable_second


def test_missing_llm_key_falls_back_to_rule_based(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    proposal, _ = runner.propose(Path.cwd(), "openai", {}, 0)
    assert proposal.source == "rule_based"
    assert proposal.provider_error is not None


def test_evolve_block_rejects_non_constant_code():
    try:
        runner.parse_constant_block("LOOKBACK = int(open('x').read())")
    except ValueError as exc:
        assert "numeric constant" in str(exc)
    else:
        raise AssertionError("non-constant evolve block accepted")


def test_candidate_improvement_requires_matching_stress_pass():
    baseline = {
        "summary": {"dsr": 0.90, "pbo": 0.2},
        "stress_cases": {runner.TWO_TICK_CASE: {"best": {"event_sharpe": 1.0, "fills": 10}}},
    }
    better_but_stress_fail = {
        "summary": {"dsr": 0.99, "pbo": 0.1},
        "stress_cases": {runner.TWO_TICK_CASE: {"best": {"event_sharpe": -0.2, "fills": 10}}},
    }
    stress_pass = {
        "summary": {"dsr": 0.91, "pbo": 0.1},
        "stress_cases": {runner.TWO_TICK_CASE: {"best": {"event_sharpe": 0.8, "fills": 10}}},
    }
    assert runner.candidate_improved(baseline, better_but_stress_fail) is False
    assert runner.candidate_improved(baseline, stress_pass) is True


def test_evidence_trial_count_and_cap_use_metric_rows():
    text = '{"experiment_id":"a","metrics":{"event_sharpe":1}}\n{"event":"round_status"}\n{"experiment_id":"b","metrics":{"event_sharpe":0}}\n'
    assert runner.experiment_rows_in_text(text) == 2
    status = runner.hard_stop_status({"dsr": 0.0, "pbo": 1.0, "two_tick_stress_pass": False}, 501)
    assert status["stop_spawning"] is True
    assert status["stop_reason"] == "max_trials_exceeded"


def test_runner_stops_before_mutation_when_hard_stop_is_active(monkeypatch):
    monkeypatch.setattr(
        runner,
        "hard_stop_status",
        lambda metrics, n_trials: {"stop_spawning": True, "stop_reason": "all_gates_passed", "n_trials": 10},
    )
    result = runner.run_once(Path.cwd(), execute=True, rows=30, provider="rule_based")
    assert result["action"] == "skipped"
    assert result["reason"] == "all_gates_passed"


def test_provider_list_is_devin_free():
    assert runner.PROVIDERS == {"gemini", "openai", "anthropic", "openrouter", "ollama", "rule_based"}
    assert "devin" not in json.dumps(sorted(runner.PROVIDERS))
