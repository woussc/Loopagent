"""Hostile future-mutation leakage red-team.

Every checkpoint asserts bit-for-bit equality, not approximate numerical equality.
If any implementation row at time t changes after rows t+1..T are corrupted, the
test fails immediately.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from allocator import (
    causal_momentum_signals,
    point_in_time_causal_ohlcv_weights,
    point_in_time_inverse_vol_weights,
    walkforward_allocate,
)
from data_adapter import max_experiment_count
from gatekeeper_cli import append_next_hypotheses, build_zero_approval_remediation_directives
from skfolio.optimization import InverseVolatility


def make_ohlcv(n: int = 180, seed: int = 73003) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range("2021-01-04", periods=n)
    market = rng.normal(0.0004, 0.009, n)
    close = 100.0 * np.exp(np.cumsum(market))
    open_ = close * np.exp(rng.normal(0.0, 0.001, n))
    spread = np.abs(rng.normal(0.004, 0.001, n))
    return pd.DataFrame(
        {
            "open": open_,
            "high": np.maximum(open_, close) * (1.0 + spread),
            "low": np.minimum(open_, close) * (1.0 - spread),
            "close": close,
            "volume": rng.integers(100_000, 3_000_000, n).astype(float),
        },
        index=dates,
    )


def mutate_future(frame: pd.DataFrame, as_of: pd.Timestamp, seed: int) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    mutated = frame.copy(deep=True)
    future = mutated.index > as_of
    for column in ["open", "high", "low", "close", "volume"]:
        noise = rng.normal(0.0, 0.25, future.sum())
        if column == "volume":
            mutated.loc[future, column] *= np.exp(noise)
        else:
            mutated.loc[future, column] *= np.exp(noise)
    return mutated


def assert_float64_bit_identical(left, right) -> None:
    left_arr = np.asarray(left, dtype=np.float64)
    right_arr = np.asarray(right, dtype=np.float64)
    assert left_arr.shape == right_arr.shape
    assert left_arr.dtype == right_arr.dtype == np.float64
    assert left_arr.tobytes() == right_arr.tobytes()


@pytest.mark.parametrize("checkpoint_index", [55, 89, 134, 170])
def test_signals_at_t_are_bit_identical_when_future_ohlcv_mutates(checkpoint_index: int) -> None:
    frame = make_ohlcv()
    as_of = frame.index[checkpoint_index]
    baseline = causal_momentum_signals(frame)
    for seed in [1, 17, 999]:
        mutated = mutate_future(frame, as_of, seed)
        observed = causal_momentum_signals(mutated)
        assert_float64_bit_identical(
            np.float64(baseline.loc[as_of]),
            np.float64(observed.loc[as_of]),
        )


@pytest.mark.parametrize("checkpoint_index", [55, 89, 134, 170])
def test_weights_at_t_are_bit_identical_when_future_ohlcv_mutates(checkpoint_index: int) -> None:
    frame = make_ohlcv()
    as_of = frame.index[checkpoint_index]
    # Duplicate/modulate the same asset into a small deterministic multi-asset panel.
    prices = pd.DataFrame(
        {
            "AAA": frame["close"],
            "BBB": frame["close"] * np.linspace(0.8, 1.2, len(frame)),
            "CCC": frame["close"] ** 0.98,
        },
        index=frame.index,
    )
    baseline = point_in_time_inverse_vol_weights(prices, as_of)
    for seed in [2, 23, 1001]:
        mutated_frame = mutate_future(frame, as_of, seed)
        mutated_prices = prices.copy(deep=True)
        future = mutated_prices.index > as_of
        mutated_prices.loc[future, "AAA"] = mutated_frame.loc[future, "close"].to_numpy()
        mutated_prices.loc[future, "BBB"] *= np.exp(np.random.default_rng(seed).normal(0, 0.2, future.sum()))
        mutated_prices.loc[future, "CCC"] *= np.exp(np.random.default_rng(seed + 1).normal(0, 0.2, future.sum()))
        observed = point_in_time_inverse_vol_weights(mutated_prices, as_of)
        assert_float64_bit_identical(baseline, observed)


@pytest.mark.parametrize("checkpoint_index", [55, 89, 134, 170])
def test_full_ohlcv_weights_at_t_are_bit_identical_when_future_rows_mutate(checkpoint_index: int) -> None:
    frame = make_ohlcv()
    as_of = frame.index[checkpoint_index]
    baseline = point_in_time_causal_ohlcv_weights(frame, as_of)
    for seed in [3, 31, 2003]:
        mutated = mutate_future(frame, as_of, seed)
        observed = point_in_time_causal_ohlcv_weights(mutated, as_of)
        assert_float64_bit_identical(baseline, observed)


def test_future_mutation_control_detects_an_actual_leak() -> None:
    """Sensitivity control: the harness must detect even a one-row lookahead."""
    frame = make_ohlcv()
    as_of = frame.index[100]
    baseline = causal_momentum_signals(frame)
    mutated = mutate_future(frame, as_of, 7)

    def intentionally_leaky_signal(data: pd.DataFrame) -> pd.Series:
        # Deliberately uses tomorrow's close.  This function is only a negative
        # control and is not used by production audit code.
        return causal_momentum_signals(data) + data["close"].shift(-1).fillna(0.0) * 1e-12

    leaky_base = intentionally_leaky_signal(frame).loc[as_of]
    leaky_mutated = intentionally_leaky_signal(mutated).loc[as_of]
    assert np.float64(leaky_base).tobytes() != np.float64(leaky_mutated).tobytes()
    assert np.float64(baseline.loc[as_of]).tobytes() != np.float64(leaky_base).tobytes()


def make_multiasset_session1_data(n: int = 300, seed: int = 4101) -> dict[str, pd.DataFrame]:
    columns = [
        "SPY", "QQQ", "IWM", "DIA", "EFA", "EEM", "TLT", "IEF", "LQD", "HYG",
        "GLD", "SLV", "XLF", "XLE", "XLK", "BTC-USD", "ETH-USD", "SOL-USD", "XRP-USD", "DOGE-USD",
    ]
    dates = pd.bdate_range("2020-01-01", periods=n)
    rng = np.random.default_rng(seed)
    close = pd.DataFrame(
        100.0 * np.cumprod(1.0 + rng.normal(0.0003, 0.01, (n, len(columns))), axis=0),
        index=dates,
        columns=columns,
    )
    data = {
        "open": close * np.exp(rng.normal(0.0, 0.001, close.shape)),
        "high": close * 1.005,
        "low": close * 0.995,
        "close": close.copy(),
        "volume": pd.DataFrame(
            rng.integers(100_000, 2_000_000, close.shape).astype(float),
            index=dates,
            columns=columns,
        ),
    }
    data["tradable"] = pd.DataFrame(1.0, index=dates, columns=columns)
    return data


AUDITED_CANDIDATE_V1_SHA256 = "c01ab587509c3ded7c8614c98cd8274b29c8739742c96ab7b9c30e3ee48bcae6"
AUDITED_CANDIDATE_V2_SHA256 = "d55c17757ee256d3a3e1b75b2ead2e249ddf2f302079c03c925f1b8218b4277a"
REVIEWED_CANDIDATE_FIXTURES = (
    ("session1_strategy_candidate_v1.py", AUDITED_CANDIDATE_V1_SHA256),
    ("session1_strategy_candidate_v2.py", AUDITED_CANDIDATE_V2_SHA256),
)


def canonical_python_sha256(payload: bytes) -> str:
    return hashlib.sha256(payload.replace(b"\r\n", b"\n")).hexdigest()


def load_session1_candidate(fixture_name: str, expected_hash: str):
    target = Path(__file__).resolve().parents[1] / "fixtures" / fixture_name
    payload = target.read_bytes()
    assert canonical_python_sha256(payload) == expected_hash
    module_name = f"session1_strategy_candidate_leakage_test_{target.stem}"
    spec = importlib.util.spec_from_file_location(module_name, target)
    module = importlib.util.module_from_spec(spec)
    assert spec is not None and spec.loader is not None
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def test_reviewed_session1_candidate_fixture_matches_upstream_branch() -> None:
    repo_root = Path(__file__).resolve().parents[2]
    ref = "origin/session-1-autoresearch-vector"
    branch_path = "01_autoresearch_vector/strategy_candidate.py"
    try:
        payload = subprocess.check_output(["git", "show", f"{ref}:{branch_path}"], cwd=repo_root)
    except (subprocess.CalledProcessError, FileNotFoundError):
        pytest.skip("Session 1 candidate branch is not available in this clone")
    assert canonical_python_sha256(payload) == AUDITED_CANDIDATE_V2_SHA256


@pytest.mark.parametrize("fixture_name,expected_hash", REVIEWED_CANDIDATE_FIXTURES)
@pytest.mark.parametrize("checkpoint_index", [180, 240])
def test_session1_upstream_signals_are_bit_identical_when_future_rows_mutate(
    checkpoint_index: int,
    fixture_name: str,
    expected_hash: str,
) -> None:
    candidate = load_session1_candidate(fixture_name, expected_hash)
    data = make_multiasset_session1_data()
    dates = data["close"].index
    as_of = dates[checkpoint_index]
    baseline = candidate.generate_signals(data)

    mutated = {field: frame.copy(deep=True) for field, frame in data.items()}
    future = dates > as_of
    for field in ["open", "high", "low", "close", "volume"]:
        mutated[field].loc[future] *= 1.37
    observed = candidate.generate_signals(mutated)

    assert_float64_bit_identical(
        baseline.loc[:as_of].to_numpy(dtype=np.float64),
        observed.loc[:as_of].to_numpy(dtype=np.float64),
    )


def test_parameterized_upstream_log_wins_over_bookkeeping_count_tie(tmp_path: Path) -> None:
    bookkeeping = tmp_path / "EXPERIMENTS.jsonl"
    upstream_dir = tmp_path / "upstream"
    upstream_dir.mkdir()
    upstream = upstream_dir / "EXPERIMENTS.jsonl"
    bookkeeping.write_text(
        '{"event":"hostile_audit_completed","n_trials":31}\n',
        encoding="utf-8",
    )
    upstream.write_text(
        '{"experiment_id":"trial-1","N_trials_cumulative":31,"params":{"x":1}}\n',
        encoding="utf-8",
    )
    count, selected = max_experiment_count([bookkeeping, upstream])
    assert count == 31
    assert selected == upstream


def test_walkforward_positions_drift_between_scheduled_rebalances() -> None:
    rng = np.random.default_rng(9917)
    dates = pd.bdate_range("2022-01-03", periods=65)
    returns = pd.DataFrame(
        rng.normal(0.003, 0.01, (65, 3)),
        index=dates,
        columns=["A", "B", "C"],
    )
    _pnl, path = walkforward_allocate(
        returns,
        InverseVolatility(),
        train_window=40,
        rebalance_every=10,
    )
    assets = list(returns.columns)
    first_rebalance = 40
    assert path["turnover"].iloc[first_rebalance] > 0.0
    assert not np.allclose(
        path[assets].iloc[first_rebalance].to_numpy(dtype=float),
        path[assets].iloc[first_rebalance + 1].to_numpy(dtype=float),
    )
    nonzero_turnover_positions = np.flatnonzero(path["turnover"].to_numpy(dtype=float) > 0.0)
    assert nonzero_turnover_positions.tolist() == [40, 50, 60]


def test_rebalance_fees_reduce_net_equity_denominator_in_position_drift() -> None:
    rng = np.random.default_rng(9917)
    dates = pd.bdate_range("2022-01-03", periods=65)
    returns = pd.DataFrame(
        rng.normal(0.003, 0.01, (65, 3)),
        index=dates,
        columns=["A", "B", "C"],
    )
    _free_pnl, free_path = walkforward_allocate(
        returns,
        InverseVolatility(),
        train_window=40,
        rebalance_every=10,
        cost_bps=0.0,
    )
    _cost_pnl, cost_path = walkforward_allocate(
        returns,
        InverseVolatility(),
        train_window=40,
        rebalance_every=10,
        cost_bps=5.0,
    )
    assets = list(returns.columns)
    after_first_rebalance = 41
    assert (
        cost_path[assets].iloc[after_first_rebalance].sum()
        > free_path[assets].iloc[after_first_rebalance].sum()
    )


def test_zero_approval_directives_are_exactly_three_and_machine_readable(tmp_path: Path) -> None:
    overfit = SimpleNamespace(
        dsr=0.97,
        pbo=0.21,
        is_sharpe=1.2,
        oos_sharpe=-0.2,
        retention_ratio=-0.17,
        n_trials=31,
    )
    directives = build_zero_approval_remediation_directives(overfit, {"passed": True})
    assert len(directives) == 3
    assert {item["action"] for item in directives} == {
        "reduce_turnover",
        "add_regime_filter",
        "cut_feature_count",
    }
    target = tmp_path / "NEXT_HYPOTHESES.md"
    append_next_hypotheses([], target, directives=directives)
    text = target.read_text(encoding="utf-8")
    json_block = text.split("```json", 1)[1].split("```", 1)[0]
    parsed = json.loads(json_block)
    assert len(parsed) == 3
    assert all(item["parameter_patch"] and item["success_criteria"] for item in parsed)
