"""Hostile auditor worker for the autoresearch loop.

The auditor is deliberately separate from the mutation engine.  It performs
static source checks and a future-mutation causality probe; evaluator.py then
supplies cost/lag/stability evidence for the keep-or-discard gate.
"""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import evaluator  # noqa: E402
import strategy_candidate  # noqa: E402

CANDIDATE_PATH = ROOT / "strategy_candidate.py"


def static_audit(path: str | Path = CANDIDATE_PATH) -> dict:
    source = Path(path).read_text(encoding="utf-8")
    reasons: list[str] = []
    if source.count("# EVOLVE-BLOCK-START") != 1 or source.count("# EVOLVE-BLOCK-END") != 1:
        reasons.append("expected exactly one EVOLVE-BLOCK pair")
    forbidden = [
        "shift(-",
        ".shift(-",
        "LOCKED_START",
        "LOCKED_END",
        "2024-12-01",
        "2026-12-01",
        "pd.read_parquet",
        "pd.read_csv",
        "macro_factors",
        "yf.download",
    ]
    for token in forbidden:
        if token in source:
            reasons.append(f"forbidden token in mutable candidate: {token}")
    try:
        compile(source, str(path), "exec")
    except SyntaxError as exc:
        reasons.append(f"syntax error: {exc}")
    return {"pass": not reasons, "failure_reasons": reasons, "worker": "hostile_static"}


# Additive post-cutoff shocks for macro factor columns, in each column's own
# units (percentage points for yields/OAS, bps for the 2s10s spread, index
# points for the broad dollar).  Unknown macro columns fall back to their
# own sample standard deviation.
MACRO_SHOCK_SCALES = {
    "US10Y": 0.5,
    "US2Y": 0.5,
    "HY_OAS": 0.5,
    "SPREAD_2S10S_BPS": 50.0,
    "DXY_BROAD": 5.0,
}


def future_mutation_audit(
    data: dict[str, pd.DataFrame],
    cutoff_fraction: float = 0.70,
    candidate=None,
) -> dict:
    """Changing rows after a cutoff must not alter signals at or before it.

    ``candidate`` optionally supplies an object with ``generate_signals``
    (e.g. a freshly rendered template) instead of reloading
    ``strategy_candidate.py`` from disk.
    """
    reasons: list[str] = []
    max_diff: float | None = None
    nan_mismatch = False
    try:
        if candidate is None:
            candidate = importlib.reload(strategy_candidate)
        baseline = candidate.generate_signals(data)
        close = data["close"]
        pos = max(20, min(len(close) - 2, int(len(close) * cutoff_fraction)))
        cutoff = close.index[pos]

        shocked = {field: frame.copy(deep=True) for field, frame in data.items()}
        mask = close.index > cutoff
        rng = np.random.default_rng(991)
        shock = 1.0 + rng.normal(0.0, 0.015, size=(int(mask.sum()), len(close.columns)))
        for field in ("open", "high", "low", "close"):
            shocked[field].loc[mask, :] = shocked[field].loc[mask, :].to_numpy() * shock
        shocked["volume"].loc[mask, :] = shocked["volume"].loc[mask, :].to_numpy() * 1.37
        if "macro" in shocked:
            # Macro factors are inputs too: shock them additively after the
            # cutoff or a candidate reading future macro prints would pass
            # this probe unnoticed.  NaN prints are shocked from a zero base
            # so "future value appears" leakage is also caught.
            macro = shocked["macro"]
            for col in macro.columns:
                scale = MACRO_SHOCK_SCALES.get(str(col))
                if scale is None:
                    col_std = float(pd.to_numeric(macro[col], errors="coerce").std())
                    scale = col_std if np.isfinite(col_std) and col_std > 0.0 else 1.0
                shocked["macro"].loc[mask, col] = (
                    pd.to_numeric(macro.loc[mask, col], errors="coerce").fillna(0.0) + scale
                )

        mutated = candidate.generate_signals(shocked)
        before = baseline.loc[:cutoff]
        after_shock_before = mutated.loc[:cutoff]
        nan_mismatch = bool((before.isna() != after_shock_before.isna()).to_numpy().any())
        both_present = before.notna() & after_shock_before.notna()
        diff = (before.where(both_present) - after_shock_before.where(both_present)).abs().to_numpy()
        finite_diff = diff[np.isfinite(diff)]
        max_diff = float(finite_diff.max()) if finite_diff.size else 0.0
        if nan_mismatch or max_diff > 1e-10:
            reasons.append(f"future-mutation leakage probe changed pre-cutoff signals by {max_diff:.3g}")
    except Exception as exc:  # hostile audit must surface, not hide, exceptions
        reasons.append(f"future-mutation probe exception: {type(exc).__name__}: {exc}")
    return {
        "pass": not reasons,
        "failure_reasons": reasons,
        "worker": "hostile_future_mutation",
        "max_diff": max_diff,
        "nan_mismatch": nan_mismatch,
    }


def evaluator_control_audit() -> dict:
    reasons: list[str] = []
    if evaluator.EXECUTION_LAG_BARS != 1:
        reasons.append(f"execution lag is {evaluator.EXECUTION_LAG_BARS}, expected 1 bar")
    if abs(evaluator.ETF_COST - 0.0010) > 1e-12:
        reasons.append("ETF cost is not 10 bps")
    if abs(evaluator.CRYPTO_COST - 0.0020) > 1e-12:
        reasons.append("crypto cost is not 20 bps")
    if evaluator.LOCKED_START != pd.Timestamp("2024-12-01") or evaluator.LOCKED_END != pd.Timestamp("2026-12-01"):
        reasons.append("locked holdout boundaries changed")
    if not evaluator.FROZEN_EVALUATOR:
        reasons.append("evaluator frozen flag missing")
    return {"pass": not reasons, "failure_reasons": reasons, "worker": "hostile_evaluator_controls"}


def combine_audits(*audits: dict) -> dict:
    reasons = []
    for audit in audits:
        reasons.extend(audit.get("failure_reasons", []))
    return {
        "pass": not reasons,
        "failure_reasons": reasons,
        "audits": list(audits),
    }


def audit_worker(task: str, payload=None) -> dict:
    if task == "static":
        return static_audit()
    if task == "future_mutation":
        return future_mutation_audit(payload)
    if task == "controls":
        return evaluator_control_audit()
    raise ValueError(f"unknown audit task {task}")
