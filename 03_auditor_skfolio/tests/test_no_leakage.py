"""Hostile future-mutation leakage red-team.

Every checkpoint asserts bit-for-bit equality, not approximate numerical equality.
If any implementation row at time t changes after rows t+1..T are corrupted, the
test fails immediately.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from allocator import (
    causal_momentum_signals,
    point_in_time_causal_ohlcv_weights,
    point_in_time_inverse_vol_weights,
)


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
