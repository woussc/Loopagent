from __future__ import annotations

import importlib.util
import sys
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


def _synthetic_panel(rows: int = 400, seed: int = 42) -> dict[str, pd.DataFrame]:
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2020-01-01", periods=rows, freq="B")
    cols = ["SPY", "QQQ", "TLT", "IEF", "HYG", "GLD", "XLE", "BTC-USD", "ETH-USD"]
    close_data = {}
    for c in cols:
        vol = 0.03 if "-USD" in c else 0.01
        rets = rng.normal(0.0004, vol, size=rows)
        close_data[c] = 100.0 * np.exp(np.cumsum(rets))
    close = pd.DataFrame(close_data, index=idx)
    return {
        "open": close * 0.999,
        "high": close * 1.01,
        "low": close * 0.99,
        "close": close,
        "volume": pd.DataFrame(1_000_000.0, index=idx, columns=cols),
        "tradable": pd.DataFrame(1.0, index=idx, columns=cols),
    }


def test_vuca_tsmom_parity_is_registered_and_renders():
    me = _load_module("mutation_engine_test", "01_autoresearch_vector/mutation_engine.py")
    assert "vuca_tsmom_parity" in me.STRUCTURAL_ARCHETYPES
    src = me.render_structural_strategy(
        params=me.STRUCTURAL_ARCHETYPES["vuca_tsmom_parity"]["params"],
        hypothesis="test vuca render",
        structure="vuca_tsmom_parity",
    )
    assert "vuca_tsmom_parity" in src
    assert "# EVOLVE-BLOCK-START" in src and "# EVOLVE-BLOCK-END" in src


def test_strategy_candidate_is_causal_bounded_and_sparse():
    sc = _load_module("strategy_candidate_test", "01_autoresearch_vector/strategy_candidate.py")
    panel = _synthetic_panel(rows=420, seed=7)
    sig = sc.generate_signals(panel)

    assert sig.index.equals(panel["close"].index)
    assert list(sig.columns) == list(panel["close"].columns)

    # Sparse low-turnover check: most rows after warmup should be NaN (hold days)
    post_warmup = sig.iloc[260:]
    finite_rows = post_warmup.notna().any(axis=1).sum()
    assert 1 <= finite_rows < len(post_warmup) // 5

    # Bounds check on finite weights
    finite_vals = sig.to_numpy(dtype=float)
    mask = np.isfinite(finite_vals)
    assert (finite_vals[mask] >= 0.0).all()
    assert (finite_vals[mask] <= 1.0).all()
    gross = sig.dropna(how="all").sum(axis=1)
    assert (gross <= 1.0 + 1e-9).all()

    # Future-mutation leakage check: corrupting future bars cannot change past signals
    mut = {k: v.copy() for k, v in panel.items()}
    cut = panel["close"].index[340]
    for field in ("open", "high", "low", "close"):
        mut[field].loc[cut:] = mut[field].loc[cut:] * 4.5
    sig_mut = sc.generate_signals(mut)
    diff = (sig.loc[: panel["close"].index[339]].fillna(-999.0) - sig_mut.loc[: panel["close"].index[339]].fillna(-999.0)).abs().max().max()
    assert diff == 0.0


def test_crashed_trials_do_not_increment_cumulative_n_trials():
    src = (REPO_ROOT / "01_autoresearch_vector/research_loop.py").read_text(encoding="utf-8")
    assert 'trial_index if status == "crash" else trial_index + 1' in src


def test_mutation_provider_prompt_dynamically_includes_all_archetypes():
    me = _load_module("mutation_engine", "01_autoresearch_vector/mutation_engine.py")
    mp = _load_module("mutation_providers_test", "01_autoresearch_vector/mutation_providers.py")
    prompt = mp._prompt(0, [])
    assert "vuca_tsmom_parity" in prompt
    for name in me.STRUCTURAL_ARCHETYPES:
        assert name in prompt
    # Dynamic, not hardcoded: a newly registered archetype appears with no
    # prompt-code change.
    me.STRUCTURAL_ARCHETYPES["future_test_archetype"] = {
        "label": "test",
        "params": {},
        "int_ranges": {},
        "float_ranges": {},
        "stability": (),
    }
    try:
        assert "future_test_archetype" in mp._prompt(0, [])
    finally:
        del me.STRUCTURAL_ARCHETYPES["future_test_archetype"]


def _rendered_vuca_module():
    me = _load_module("mutation_engine_v2", "01_autoresearch_vector/mutation_engine.py")
    src = me.render_structural_strategy(
        params=me.STRUCTURAL_ARCHETYPES["vuca_tsmom_parity"]["params"],
        hypothesis="VUCA Edge Generator Iteration 2 test render",
        structure="vuca_tsmom_parity",
    )
    namespace: dict = {}
    exec(compile(src, "strategy_candidate.py", "exec"), namespace)
    return me, namespace


def test_edge_generator_v2_params_bounded():
    me = _load_module("mutation_engine_v2_params", "01_autoresearch_vector/mutation_engine.py")
    spec = me.STRUCTURAL_ARCHETYPES["vuca_tsmom_parity"]
    assert spec["params"]["defensive_cap"] == 0.50
    assert spec["params"]["corr_excess_threshold"] == 0.15
    assert spec["params"]["corr_floor"] == 0.65
    assert spec["params"]["crypto_max_weight"] <= 0.08
    assert spec["float_ranges"]["crypto_max_weight"][1] <= 0.08
    for key, (lo, hi) in spec["float_ranges"].items():
        assert lo <= spec["params"][key] <= hi


def test_edge_generator_v2_leakage_bounds_sparsity():
    _, candidate = _rendered_vuca_module()
    panel = _synthetic_panel(rows=520, seed=11)
    sig = candidate["generate_signals"](panel)

    post_warmup = sig.iloc[300:]
    finite_rows = post_warmup.notna().any(axis=1).sum()
    assert 1 <= finite_rows < len(post_warmup) // 5

    finite = sig.to_numpy(dtype=float)
    mask = np.isfinite(finite)
    assert (finite[mask] >= 0.0).all()
    assert (finite[mask] <= 1.0).all()
    gross = sig.dropna(how="all").sum(axis=1)
    assert (gross <= 1.0 + 1e-9).all()
    for col in sig.columns:
        if "-USD" in col:
            assert sig[col].max() <= 0.08 + 1e-9
    defensive = [c for c in ("GLD", "IEF", "TLT") if c in sig.columns]
    assert sig[defensive].sum(axis=1).max() <= 0.50 + 1e-9

    mut = {k: v.copy() for k, v in panel.items()}
    cut = panel["close"].index[430]
    for field in ("open", "high", "low", "close"):
        mut[field].loc[cut:] = mut[field].loc[cut:] * 4.5
    sig_mut = candidate["generate_signals"](mut)
    diff = (
        sig.loc[: panel["close"].index[429]].fillna(-999.0)
        - sig_mut.loc[: panel["close"].index[429]].fillna(-999.0)
    ).abs().max().max()
    assert diff == 0.0


def _trend_panel(defensive_drift: float, rows: int = 420) -> dict[str, pd.DataFrame]:
    idx = pd.date_range("2020-01-01", periods=rows, freq="B")
    drifts = {
        "SPY": -0.0012,
        "QQQ": -0.0012,
        "HYG": -0.0010,
        "GLD": defensive_drift,
        "IEF": defensive_drift,
        "TLT": defensive_drift,
        "BTC-USD": -0.0020,
    }
    noise = np.where(np.arange(rows) % 2 == 0, 0.0004, -0.0004)
    close = pd.DataFrame(
        {c: 100.0 * np.exp(np.cumsum(d + noise)) for c, d in drifts.items()}, index=idx
    )
    return {
        "open": close * 0.999,
        "high": close * 1.01,
        "low": close * 0.99,
        "close": close,
        "volume": pd.DataFrame(1_000_000.0, index=idx, columns=close.columns),
        "tradable": pd.DataFrame(1.0, index=idx, columns=close.columns),
    }


def test_safe_haven_rotation_and_cash_when_defensives_fall():
    _, candidate = _rendered_vuca_module()

    # Risk assets trend down, safe havens trend up: unused budget rotates
    # into GLD/IEF/TLT, capped at defensive_cap.
    sig = candidate["generate_signals"](_trend_panel(defensive_drift=0.0006))
    last = sig.dropna(how="all").iloc[-1]
    assert last[["GLD", "IEF", "TLT"]].sum() > 0.0
    assert last[["GLD", "IEF", "TLT"]].sum() <= 0.50 + 1e-9
    assert last[["SPY", "QQQ", "HYG", "BTC-USD"]].sum() == 0.0

    # Safe havens also trend down (2022-style): remainder stays in cash.
    sig_down = candidate["generate_signals"](_trend_panel(defensive_drift=-0.0008))
    last_down = sig_down.dropna(how="all").iloc[-1]
    assert last_down.sum() == 0.0
