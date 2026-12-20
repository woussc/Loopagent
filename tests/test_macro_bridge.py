"""Macro bridge: causal macro loader, macro_regime_parity, auditor shocks."""

from __future__ import annotations

import importlib.util
import sys
import types
from pathlib import Path

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[1]


def _load_module(name: str, rel_path: str):
    path = REPO_ROOT / rel_path
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def _synthetic_panel(rows: int = 420, seed: int = 11, macro=None) -> dict[str, pd.DataFrame]:
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2020-01-01", periods=rows)
    cols = ["SPY", "QQQ", "IWM", "TLT", "IEF", "HYG", "GLD", "XLE", "BTC-USD"]
    close = pd.DataFrame(
        {
            c: 100.0 * np.exp(np.cumsum(rng.normal(0.0004, 0.01, size=rows)))
            for c in cols
        },
        index=idx,
    )
    panel = {
        "open": close * 0.999,
        "high": close * 1.01,
        "low": close * 0.99,
        "close": close,
        "volume": pd.DataFrame(1_000_000.0, index=idx, columns=cols),
        "tradable": pd.DataFrame(1.0, index=idx, columns=cols),
    }
    if macro is not None:
        panel["macro"] = macro
    return panel


def _render(me, structure: str, params: dict):
    source = me.render_structural_strategy(params, f"test {structure}", structure)
    namespace: dict = {}
    exec(compile(source, "strategy_candidate.py", "exec"), namespace)
    return source, namespace


# --- loader causality -------------------------------------------------------


def test_load_macro_panel_is_lagged_ffill_only(tmp_path):
    data_loader = _load_module("data_loader_macro_test", "01_autoresearch_vector/data_loader.py")
    idx = pd.bdate_range("2024-01-01", periods=6)  # Mon..Mon
    csv_path = tmp_path / "macro.csv"
    # Prints on idx[0] and idx[3] only; gaps must forward-fill, never backfill.
    pd.DataFrame(
        {
            "date": [idx[0], idx[3]],
            "US10Y": [4.0, 4.5],
            "US2Y": [4.2, 4.1],
            "HY_OAS": [3.0, 3.6],
            "SPREAD_2S10S_BPS": [-20.0, 40.0],
            "DXY_BROAD": [120.0, 121.0],
        }
    ).to_csv(csv_path, index=False)

    macro = data_loader.load_macro_panel(idx, path=csv_path)

    assert list(macro.columns) == data_loader.MACRO_COLUMNS
    assert macro.index.equals(idx)
    # shift(1): first row has no prior print; row t holds the ffilled print
    # from t-1, so the idx[3] jump first appears at idx[4].
    assert macro.iloc[0].isna().all()
    assert macro["HY_OAS"].iloc[1] == 3.0
    assert macro["HY_OAS"].iloc[3] == 3.0
    assert macro["HY_OAS"].iloc[4] == 3.6
    assert macro["US10Y"].iloc[5] == 4.5


def test_load_macro_panel_missing_file_or_columns_is_nan_frame(tmp_path):
    data_loader = _load_module("data_loader_macro_test2", "01_autoresearch_vector/data_loader.py")
    idx = pd.bdate_range("2024-01-01", periods=4)

    missing = data_loader.load_macro_panel(idx, path=tmp_path / "nope.csv")
    assert missing.shape == (4, len(data_loader.MACRO_COLUMNS))
    assert missing.isna().all().all()
    assert missing.index.equals(idx)

    partial = tmp_path / "partial.csv"
    pd.DataFrame({"date": idx, "US10Y": 4.0}).to_csv(partial, index=False)
    frame = data_loader.load_macro_panel(idx, path=partial)
    assert frame.isna().all().all()
    assert list(frame.columns) == data_loader.MACRO_COLUMNS


# --- archetype registration -------------------------------------------------


def test_macro_regime_parity_registered_with_expected_ranges():
    me = _load_module("mutation_engine_macro_test", "01_autoresearch_vector/mutation_engine.py")
    spec = me.STRUCTURAL_ARCHETYPES["macro_regime_parity"]
    assert spec["params"] == {
        "vol_window": 63,
        "top_n": 7,
        "rebalance_interval": 25,
        "max_weight": 0.18,
        "credit_dampener_floor": 0.55,
    }
    assert spec["int_ranges"] == {
        "vol_window": (42, 105),
        "top_n": (5, 10),
        "rebalance_interval": (15, 35),
    }
    assert spec["float_ranges"] == {
        "max_weight": (0.12, 0.25),
        "credit_dampener_floor": (0.35, 0.85),
    }
    assert spec["stability"] == (
        "vol_window",
        "rebalance_interval",
        "max_weight",
        "credit_dampener_floor",
    )
    # vol_target is fixed in the template, not a mutated param.
    assert "vol_target" not in spec["params"]
    source, _ = _render(me, "macro_regime_parity", spec["params"])
    assert "# EVOLVE-BLOCK-START" in source and "# EVOLVE-BLOCK-END" in source


# --- fallback equivalence + dampener bounds ---------------------------------


def test_macro_nan_fallback_equals_monthly_parity():
    me = _load_module("mutation_engine_macro_test2", "01_autoresearch_vector/mutation_engine.py")
    trial63 = {
        "vol_window": 63,
        "top_n": 7,
        "rebalance_interval": 25,
        "max_weight": 0.18,
        "vol_target": 0.11,
    }
    _, monthly = _render(me, "monthly_parity", trial63)
    _, macro_ns = _render(
        me, "macro_regime_parity", me.STRUCTURAL_ARCHETYPES["macro_regime_parity"]["params"]
    )

    panel = _synthetic_panel()
    idx = panel["close"].index
    nan_macro = pd.DataFrame(
        np.nan,
        index=idx,
        columns=["US10Y", "US2Y", "HY_OAS", "SPREAD_2S10S_BPS", "DXY_BROAD"],
    )
    expected = monthly["generate_signals"](panel)
    for variant in (panel, {**panel, "macro": nan_macro}):
        got = macro_ns["generate_signals"](variant)
        pd.testing.assert_frame_equal(got, expected)


def test_dampener_bounds_under_stressed_macro():
    me = _load_module("mutation_engine_macro_test3", "01_autoresearch_vector/mutation_engine.py")
    params = me.STRUCTURAL_ARCHETYPES["macro_regime_parity"]["params"]
    _, macro_ns = _render(me, "macro_regime_parity", params)
    trial63 = {**params, "vol_target": 0.11}
    trial63.pop("credit_dampener_floor")
    _, monthly = _render(me, "monthly_parity", trial63)

    panel = _synthetic_panel(rows=420)
    idx = panel["close"].index
    # Calm HY_OAS for 300 sessions, then a hard stress spike with an
    # inverted curve: hy_z >> 2, so risk_scale must sit at the floor
    # (times the 0.90 inversion factor, floored) on late rebalance rows.
    hy = np.concatenate([np.full(300, 3.0), np.linspace(3.0, 8.0, 120)])
    macro = pd.DataFrame(
        {
            "US10Y": 4.0,
            "US2Y": 4.5,
            "HY_OAS": hy,
            "SPREAD_2S10S_BPS": -50.0,
            "DXY_BROAD": 120.0,
        },
        index=idx,
    )
    stressed = macro_ns["generate_signals"]({**panel, "macro": macro})
    base = monthly["generate_signals"](panel)

    finite = stressed.dropna(how="all")
    assert (finite.to_numpy() >= 0.0).all()
    assert (finite.sum(axis=1) <= 1.0 + 1e-9).all()
    assert (finite[["IEF", "GLD"]] <= params["max_weight"] + 1e-9).all().all()

    nondef = [c for c in panel["close"].columns if c not in ("IEF", "TLT", "GLD")]
    late = finite.index[-3:]
    for date in late:
        base_nondef = base.loc[date, nondef].sum()
        if base_nondef <= 0:
            continue
        ratio = stressed.loc[date, nondef].sum() / base_nondef
        # Dampened, but never below the floor.
        assert params["credit_dampener_floor"] - 1e-9 <= ratio < 0.95


# --- auditor: macro shock + static tokens -----------------------------------


def test_auditor_macro_shock_leakage_and_static_tokens(tmp_path):
    me = _load_module("mutation_engine_macro_test4", "01_autoresearch_vector/mutation_engine.py")
    auditor = _load_module("auditor_macro_test", "01_autoresearch_vector/auditor.py")
    params = me.STRUCTURAL_ARCHETYPES["macro_regime_parity"]["params"]
    source, namespace = _render(me, "macro_regime_parity", params)

    panel = _synthetic_panel(rows=420)
    idx = panel["close"].index
    rng = np.random.default_rng(5)
    panel["macro"] = pd.DataFrame(
        {
            "US10Y": 4.0 + rng.normal(0, 0.05, len(idx)).cumsum() * 0.1,
            "US2Y": 4.2,
            "HY_OAS": 3.0 + np.abs(rng.normal(0, 0.4, len(idx))),
            "SPREAD_2S10S_BPS": -20.0,
            "DXY_BROAD": 120.0,
            "EXTRA_FACTOR": rng.normal(0, 2.0, len(idx)),  # generic fallback scale
        },
        index=idx,
    )
    candidate = types.SimpleNamespace(generate_signals=namespace["generate_signals"])
    audit = auditor.future_mutation_audit(panel, candidate=candidate)
    assert audit["pass"], audit["failure_reasons"]
    assert audit["max_diff"] == 0.0
    assert audit["nan_mismatch"] is False

    clean = tmp_path / "candidate.py"
    clean.write_text(source, encoding="utf-8")
    assert auditor.static_audit(clean)["pass"]

    poisoned = tmp_path / "poisoned.py"
    poisoned.write_text(source + "\n# pd.read_csv('macro_factors.csv')\n", encoding="utf-8")
    result = auditor.static_audit(poisoned)
    assert not result["pass"]
    assert any("pd.read_csv" in r for r in result["failure_reasons"])
    assert any("macro_factors" in r for r in result["failure_reasons"])
