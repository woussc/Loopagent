"""Upstream Session 1 artifact reconstruction and hostile evaluation.

This module treats Session 1's validation window as part of the selection/in-
sample evidence because trial keep/discard decisions used it.  The locked
holdout is therefore the only true out-of-sample gate.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import types

import numpy as np
import pandas as pd

from data_adapter import (
    download_asset_ohlcv,
    load_signal_parquet,
    market_data_for_index,
    panel_missing_tickers,
    read_experiment_rows,
)
from overfit_metrics import (
    OverfitDecision,
    annualized_sharpe,
    deflated_sharpe_ratio,
    null_percentile,
    probability_of_backtest_overfitting,
    random_entry_null_benchmark,
)
from skfolio.model_selection import CombinatorialPurgedCV

LOCKED_START = pd.Timestamp("2024-12-01")
ETF_COST = 0.0010
CRYPTO_COST = 0.0020
FIXTURE_DIR = Path(__file__).resolve().parent / "fixtures"
REVIEWED_CANDIDATES = {
    "signals_v1.parquet": (
        FIXTURE_DIR / "session1_strategy_candidate_v1.py",
        "c01ab587509c3ded7c8614c98cd8274b29c8739742c96ab7b9c30e3ee48bcae6",
    ),
    "signals_v2.parquet": (
        FIXTURE_DIR / "session1_strategy_candidate_v2.py",
        "d55c17757ee256d3a3e1b75b2ead2e249ddf2f302079c03c925f1b8218b4277a",
    ),
}


def reviewed_candidate_spec(signal_path: str | Path) -> tuple[Path, str]:
    artifact_name = Path(signal_path).name
    try:
        fixture_path, expected_hash = REVIEWED_CANDIDATES[artifact_name]
    except KeyError as exc:
        raise RuntimeError(f"no reviewed Session 1 candidate fixture registered for {artifact_name}") from exc
    return fixture_path, expected_hash


@dataclass
class UpstreamAuditResult:
    decision: OverfitDecision
    candidate_returns: pd.Series
    asset_returns: pd.DataFrame
    artifacts: dict[str, pd.DataFrame]
    metadata: dict


def extract_branch_file(root: str | Path, ref: str, branch_path: str, output_dir: str | Path) -> Path | None:
    try:
        payload = subprocess.check_output(["git", "show", f"{ref}:{branch_path}"], cwd=root)
    except subprocess.CalledProcessError:
        return None
    target = Path(output_dir) / ref.replace("origin/", "").replace("/", "_") / Path(branch_path).name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(payload)
    return target


def import_python_file(path: str | Path, module_name: str) -> types.ModuleType:
    spec = importlib.util.spec_from_file_location(module_name, str(path))
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot import {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module



def canonical_python_sha256(payload: bytes) -> str:
    return hashlib.sha256(payload.replace(b"\r\n", b"\n")).hexdigest()


def load_reviewed_session1_candidate(root: str | Path, cache_dir: str | Path, signal_path: str | Path) -> types.ModuleType:
    """Load the artifact-versioned reviewed fixture after upstream hash verification.

    Branch Python is never imported directly: a research branch is mutable and
    may be writable by contributors who do not control the operator running the
    audit.  `signals_v1` and superseding `signals_v2` were produced by distinct
    reviewed candidate versions, so the fixture is selected by artifact name and
    the corresponding upstream branch state must match its recorded hash.
    """
    fixture_path, expected_hash = reviewed_candidate_spec(signal_path)
    fixture_payload = fixture_path.read_bytes()
    fixture_hash = canonical_python_sha256(fixture_payload)
    if fixture_hash != expected_hash:
        raise RuntimeError(f"reviewed Session 1 candidate fixture {fixture_path.name} no longer matches its recorded SHA-256")
    upstream_path = extract_branch_file(
        root,
        "origin/session-1-autoresearch-vector",
        "01_autoresearch_vector/strategy_candidate.py",
        cache_dir,
    )
    if upstream_path is None:
        raise RuntimeError("Session 1 strategy_candidate.py is unavailable on origin/session-1-autoresearch-vector")
    upstream_hash = canonical_python_sha256(upstream_path.read_bytes())
    if upstream_hash != expected_hash:
        raise RuntimeError(
            f"unreviewed or mismatched Session 1 strategy_candidate.py change detected for {Path(signal_path).name}; "
            "review the upstream diff, refresh the versioned candidate fixture, "
            "and update REVIEWED_CANDIDATES before auditing"
        )
    module = import_python_file(fixture_path, f"session1_strategy_candidate_reviewed_{fixture_path.stem}")
    module.__reviewed_candidate_sha256__ = expected_hash
    module.__reviewed_candidate_fixture__ = fixture_path.name
    return module

def cost_adjusted_signal_returns(
    signals: pd.DataFrame,
    close: pd.DataFrame,
    execution_lag: int = 1,
) -> tuple[pd.Series, pd.Series, pd.Series]:
    """Independent close-close evaluation with asset-specific transaction costs.

    Session 1's production evaluator uses next-open fills through vectorbt.  The
    auditor intentionally uses a simpler independent close-close implementation
    so a vectorbt-specific accounting artifact cannot hide statistical failure.
    """
    common_index = signals.index.intersection(close.index)
    sig = signals.loc[common_index, close.columns].astype(float).fillna(0.0)
    px = close.loc[common_index, sig.columns].astype(float)
    asset_returns = px.replace(0.0, np.nan).pct_change(fill_method=None).replace([np.inf, -np.inf], np.nan).fillna(0.0)
    target = sig.shift(execution_lag).fillna(0.0)
    gross = (target * asset_returns).sum(axis=1)
    delta = target.diff().fillna(0.0).abs()
    cost_rates = pd.Series(
        [CRYPTO_COST if "-USD" in str(col) else ETF_COST for col in sig.columns],
        index=sig.columns,
        dtype=float,
    )
    costs = delta.mul(cost_rates, axis=1).sum(axis=1)
    net = gross - costs
    net.name = "upstream_net_return"
    gross.name = "upstream_gross_return"
    costs.name = "upstream_cost"
    return net, gross, costs


def parse_trial_parameters(rows: list[dict]) -> list[tuple[str, dict]]:
    trials: list[tuple[str, dict]] = []
    seen: set[str] = set()
    for row in rows:
        params = row.get("params")
        experiment_id = str(row.get("experiment_id", f"trial_{len(trials)}"))
        if not isinstance(params, dict) or experiment_id in seen:
            continue
        seen.add(experiment_id)
        trials.append((experiment_id, dict(params)))
    return trials


def generate_variant_pnl(
    module: types.ModuleType,
    data: dict[str, pd.DataFrame],
    trials: list[tuple[str, dict]],
    max_workers: int = 4,
) -> tuple[dict[str, pd.Series], dict[str, str]]:
    pnl: dict[str, pd.Series] = {}
    errors: dict[str, str] = {}

    def one(item):
        experiment_id, params = item
        try:
            signals = module.generate_signals(data, params=params)
            net, _gross, _cost = cost_adjusted_signal_returns(signals, data["close"])
            return experiment_id, net, None
        except Exception as exc:
            return experiment_id, None, f"{type(exc).__name__}: {exc}"

    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futures = [pool.submit(one, item) for item in trials]
        for future in as_completed(futures):
            experiment_id, series, error = future.result()
            if error is None and series is not None:
                pnl[experiment_id] = series
            else:
                errors[experiment_id] = error or "unknown generation error"
    return pnl, errors


def trial_cpcv_matrix(
    trial_pnl: dict[str, pd.Series],
    n_folds: int = 8,
    n_test_folds: int = 2,
    purged_size: int = 5,
    embargo_size: int = 2,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    if not trial_pnl:
        return pd.DataFrame(), pd.DataFrame()
    first = next(iter(trial_pnl.values()))
    cv = CombinatorialPurgedCV(
        n_folds=n_folds,
        n_test_folds=n_test_folds,
        purged_size=purged_size,
        embargo_size=embargo_size,
    )
    is_rows: list[list[float]] = []
    oos_rows: list[list[float]] = []
    split_ids: list[str] = []
    columns = list(trial_pnl)
    for split_id, (train_idx, test_idx_list) in enumerate(cv.split(first)):
        test_idx = np.sort(np.concatenate(test_idx_list))
        if len(train_idx) < 20 or len(test_idx) < 10:
            continue
        split_ids.append(str(split_id))
        is_rows.append([annualized_sharpe(series.iloc[train_idx]) for series in trial_pnl.values()])
        oos_rows.append([annualized_sharpe(series.iloc[test_idx]) for series in trial_pnl.values()])
    return (
        pd.DataFrame(is_rows, index=split_ids, columns=columns),
        pd.DataFrame(oos_rows, index=split_ids, columns=columns),
    )


def validate_upstream_market_data(panel: pd.DataFrame, tickers: list[str], provenance: str) -> None:
    missing = panel_missing_tickers(panel, tickers)
    problems = []
    if missing:
        problems.append(f"missing authenticated OHLCV for {', '.join(missing)}")
    if provenance != "asset-yfinance":
        problems.append(f"untrusted market-data provenance {provenance}")
    if problems:
        raise ValueError("upstream audit market data is incomplete or synthetic: " + "; ".join(problems))


def evaluate_upstream_session1(
    root: str | Path,
    signals_path: str | Path,
    experiments_path: str | Path,
    cache_dir: str | Path,
    n_trials: int,
    random_runs: int = 500,
    allow_network: bool = True,
) -> UpstreamAuditResult:
    signals, signal_meta = load_signal_parquet(signals_path)
    tickers = list(signals.columns)
    start = (signals.index.min() - pd.Timedelta(days=10)).strftime("%Y-%m-%d")
    end = (signals.index.max() + pd.Timedelta(days=2)).strftime("%Y-%m-%d")
    panel, provenance = download_asset_ohlcv(
        tickers,
        start=start,
        end=end,
        cache_dir=cache_dir,
        allow_network=allow_network,
    )
    validate_upstream_market_data(panel, tickers, provenance)
    data = market_data_for_index(panel, tickers, pd.DatetimeIndex(signals.index))
    candidate, gross, costs = cost_adjusted_signal_returns(signals, data["close"])
    asset_returns = data["close"].replace(0.0, np.nan).pct_change(fill_method=None).replace([np.inf, -np.inf], np.nan).fillna(0.0)

    rows = read_experiment_rows(experiments_path)
    trials = parse_trial_parameters(rows)
    generation_errors: dict[str, str] = {}
    trial_pnl: dict[str, pd.Series] = {}
    reviewed_candidate_sha256 = None
    reviewed_candidate_fixture = None
    if trials:
        module = load_reviewed_session1_candidate(root, cache_dir, signals_path)
        reviewed_candidate_sha256 = getattr(module, "__reviewed_candidate_sha256__", None)
        reviewed_candidate_fixture = getattr(module, "__reviewed_candidate_fixture__", None)
        trial_pnl, generation_errors = generate_variant_pnl(module, data, trials)
    # CPCV must operate only inside the selection window.  Feeding locked-holdout
    # rows into CPCV training folds would let the reserved evaluation period
    # influence which trial looks best, recreating exactly the leakage this gate
    # is meant to prevent.
    selection_trial_pnl = {
        experiment_id: series.loc[series.index < LOCKED_START]
        for experiment_id, series in trial_pnl.items()
    }
    is_perf, oos_perf = trial_cpcv_matrix(selection_trial_pnl)
    pbo, pbo_details = probability_of_backtest_overfitting(is_perf, oos_perf) if not is_perf.empty else (1.0, pd.DataFrame())

    selection_mask = candidate.index < LOCKED_START
    holdout_mask = candidate.index >= LOCKED_START
    selection_returns = candidate.loc[selection_mask]
    holdout_returns = candidate.loc[holdout_mask]
    is_sharpe = annualized_sharpe(selection_returns)
    oos_sharpe = annualized_sharpe(holdout_returns)
    retention = float(oos_sharpe / is_sharpe) if abs(is_sharpe) > 1e-12 else 0.0
    dsr = deflated_sharpe_ratio(selection_returns, n_trials=max(n_trials, 1))
    # The null distribution must cover the same locked evaluation window as the
    # observed Sharpe; comparing a holdout Sharpe with full-sample random beta
    # would mix different market regimes and sample lengths.
    null = random_entry_null_benchmark(asset_returns.loc[holdout_mask], n_runs=random_runs)
    percentile = null_percentile(oos_sharpe, null["sharpes"])

    reasons: list[str] = []
    if dsr < 0.95:
        reasons.append(f"DSR {dsr:.3f} below 0.950 after exact cumulative N_trials={n_trials}")
    if pbo > 0.30:
        reasons.append(f"PBO {pbo:.3f} above 0.300 across CPCV paths reconstructed from {len(trial_pnl)} trial variants")
    if oos_sharpe < 0.5 * is_sharpe:
        reasons.append(
            f"locked-holdout Sharpe retention {retention:.1%} below 50% (selection-window Sharpe {is_sharpe:.2f}, locked holdout {oos_sharpe:.2f})"
        )

    decision = OverfitDecision(
        dsr=float(dsr),
        pbo=float(pbo),
        is_sharpe=float(is_sharpe),
        oos_sharpe=float(oos_sharpe),
        retention_ratio=float(retention),
        random_null_sharpe_p95=float(null["p95"]),
        random_null_sharpe_mean=float(null["mean"]),
        random_null_percentile=float(percentile),
        n_trials=int(n_trials),
        passed=not reasons,
        reasons=reasons,
    )
    trial_summary_rows = []
    for experiment_id, series in trial_pnl.items():
        trial_summary_rows.append(
            {
                "experiment_id": experiment_id,
                "selection_sharpe": annualized_sharpe(series.loc[series.index < LOCKED_START]),
            }
        )
    artifacts = {
        "cpcv_in_sample": is_perf,
        "cpcv_out_of_sample": oos_perf,
        "pbo_details": pbo_details,
        "trial_summary": pd.DataFrame(trial_summary_rows),
        "upstream_returns": pd.DataFrame({"net": candidate, "gross": gross, "cost": costs}),
    }
    metadata = {
        "mode": "upstream_session1_signals",
        "signal_meta": signal_meta,
        "market_data_provenance": provenance,
        "trial_count_with_params": len(trials),
        "trial_variants_reconstructed": len(trial_pnl),
        "generation_errors": generation_errors,
        "selection_window_end": "2024-11-30",
        "locked_holdout_start": str(LOCKED_START.date()),
        "locked_holdout_rows": int(holdout_mask.sum()),
        "cost_model": "10 bps ETF / 20 bps crypto one-way independent close-close approximation",
        "reviewed_candidate_sha256": reviewed_candidate_sha256,
        "reviewed_candidate_fixture": reviewed_candidate_fixture,
        "signal_artifact": Path(signals_path).name,
    }
    return UpstreamAuditResult(decision, candidate, asset_returns, artifacts, metadata)
