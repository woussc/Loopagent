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
