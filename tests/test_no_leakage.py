import importlib
import json
from pathlib import Path

import pandas as pd

vec = importlib.import_module("02_research.vectorized")
data_mod = importlib.import_module("01_data.ohlcv")
audit = importlib.import_module("03_auditor_skfolio.audit")


def test_vectorized_execution_waits_until_next_close_entry():
    closes_a = pd.Series([100.0, 101.0, 102.0, 103.0, 104.0, 105.0])
    closes_b = closes_a.copy()
    closes_b.iloc[-1] = 200.0
    weights_a = vec.momentum_vol_target_weights(closes_a, lookback=2, volatility_lookback=2)
    weights_b = vec.momentum_vol_target_weights(closes_b, lookback=2, volatility_lookback=2)
    returns_a = vec.frictionless_vectorized_returns(closes_a, weights_a)
    returns_b = vec.frictionless_vectorized_returns(closes_b, weights_b)
    assert returns_a.iloc[-2] == returns_b.iloc[-2]


def test_generated_data_is_monotonic_and_unique():
    frame = data_mod.generate_deterministic_ohlcv(rows=45, seed=4)
    assert frame["timestamp"].is_monotonic_increasing
    assert not frame["timestamp"].duplicated().any()


def test_experiment_ledger_no_leakage_flags_and_schema():
    path = Path("EXPERIMENTS.jsonl")
    assert path.exists(), "run execution verifier before committing"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert rows
    exec_rows = [row for row in rows if row.get("module") == "04_nautilus_exec"]
    assert len(exec_rows) >= 18
    for row in exec_rows:
        checks = row["no_leakage_checks"]
        assert checks["vectorized_weights_shifted_to_next_close_entry"] is True
        assert checks["decision_uses_current_and_prior_closes_only"] is True
        assert checks["data_timestamps_monotonic"] is True
        assert row["metrics"]["iterations"] > 0


def test_pbo_proxy_and_target_gate():
    assert audit.probability_of_backtest_overfitting([1, -1, 0, 2]) == 0.5
    assert audit.target_status({"sharpe": 0.9, "pbo": 0.4})["targets_met"] is True
    assert audit.target_status({"sharpe": 0.9, "pbo": 0.9})["targets_met"] is False


def test_deflated_sharpe_ratio_is_conservative_and_bounded():
    assert audit.deflated_sharpe_ratio(2.0, [2.0], 120) == 0.0
    high = audit.deflated_sharpe_ratio(2.0, [2.0] * 9, 120)
    low = audit.deflated_sharpe_ratio(0.1, [0.1] * 9, 120)
    assert 0.0 <= low < high <= 1.0
