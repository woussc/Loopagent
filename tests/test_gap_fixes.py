from __future__ import annotations

import ast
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


def test_gap1_is_sharpe_floor_in_research_loop_and_prompt():
    rl_src = (REPO_ROOT / "01_autoresearch_vector/research_loop.py").read_text(encoding="utf-8")
    assert "MIN_IS_SHARPE = 0.70" in rl_src
    assert "if is_sharpe < MIN_IS_SHARPE:" in rl_src

    mp_src = (REPO_ROOT / "01_autoresearch_vector/mutation_providers.py").read_text(encoding="utf-8")
    assert "in-sample Sharpe >= 0.70" in mp_src
    assert "vuca_tsmom_parity" in mp_src


def test_gap1_rejection_reasons_uses_evaluator_is_key():
    # Regression (run #68): evaluator returns key "is", not "in_sample".
    rl = _load_module("research_loop_test", "01_autoresearch_vector/research_loop.py")

    def trial(is_sharpe: float) -> dict:
        return {
            "audit": {"failure_reasons": []},
            "evaluation": {
                "is": {"Sharpe": is_sharpe},
                "validation": {"Sharpe": 1.50},
                "stability": {"pass": True, "worst_sharpe_drop": 0.0},
            },
        }

    below = rl.rejection_reasons(trial(0.427), best_val=1.00)
    assert any("below VUCA floor 0.70" in r for r in below)

    above = rl.rejection_reasons(trial(0.966), best_val=1.00)
    assert not any("below VUCA floor" in r for r in above)
    assert above == []


def test_gap2_vector_live_audit_runs_end_to_end():
    va = _load_module("vector_audit_test", "03_auditor_skfolio/vector_audit.py")
    rng = np.random.default_rng(123)
    idx = pd.date_range("2022-01-01", "2026-12-01", freq="B")
    cols = ["SPY", "QQQ", "TLT", "IEF", "HYG", "GLD", "XLE", "BTC-USD", "ETH-USD"]
    close_data = {
        c: 100.0 * np.exp(np.cumsum(rng.normal(0.0004, 0.02 if "-USD" in c else 0.01, size=len(idx))))
        for c in cols
    }
    close = pd.DataFrame(close_data, index=idx)
    panel = {
        "open": close * 0.999,
        "high": close * 1.01,
        "low": close * 0.99,
        "close": close,
        "volume": pd.DataFrame(1_000_000.0, index=idx, columns=cols),
        "tradable": pd.DataFrame(1.0, index=idx, columns=cols),
    }

    decision, artifacts, metadata = va.evaluate_live_vector_candidate(
        root=REPO_ROOT,
        n_trials=66,
        random_runs=50,
        panel=panel,
    )
    assert decision.valid is True
    assert metadata["mode"] == "live_vector_candidate_audit"
    assert metadata["leakage_diff"] == 0.0
    assert "vector_live_audit_summary" in artifacts
    assert not artifacts["vector_live_audit_summary"].empty


def test_gap2_load_vector_panel_uses_real_data_loader_api(monkeypatch):
    # Regression (run #70): data_loader has load_universe_panel(refresh=...),
    # not load_panel(force_refresh=...); injected-panel tests bypassed loader.
    va = _load_module("vector_audit_loader_test", "03_auditor_skfolio/vector_audit.py")
    vec_dir = str(REPO_ROOT / "01_autoresearch_vector")
    if vec_dir not in sys.path:
        sys.path.insert(0, vec_dir)
    import data_loader

    assert hasattr(data_loader, "load_universe_panel")
    sentinel = {"close": pd.DataFrame({"SPY": [100.0]})}
    calls = {}

    def fake_load_universe_panel(refresh=False):
        calls["refresh"] = refresh
        return sentinel

    monkeypatch.setattr(data_loader, "load_universe_panel", fake_load_universe_panel)
    panel, provenance = va._load_vector_panel(REPO_ROOT)
    assert panel is sentinel
    assert provenance == "yfinance_vector_universe"
    assert calls == {"refresh": False}


def test_gap2_gatekeeper_and_workflow_wire_vector_live():
    gk_src = (REPO_ROOT / "03_auditor_skfolio/gatekeeper_cli.py").read_text(encoding="utf-8")
    ast.parse(gk_src)
    assert "from vector_audit import evaluate_live_vector_candidate" in gk_src
    assert '"vector_live"' in gk_src

    wf_src = (REPO_ROOT / ".github/workflows/loop_watchdog.yml").read_text(encoding="utf-8")
    assert "--signal-source vector_live" in wf_src
    assert "--signal-source qlib" in wf_src
