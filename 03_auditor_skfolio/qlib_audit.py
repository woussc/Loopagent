"""Hostile statistical audit for upstream Session 2 Qlib backtest reports.

Audits the net return series (`return - cost`) produced by
`02_qlib_rd_loop/results/validation_qlib_backtest_report.csv` and
`02_qlib_rd_loop/results/holdout_qlib_backtest_report.csv` using the same
annualized Sharpe and López de Prado Deflated Sharpe Ratio (DSR) formulas
as `overfit_metrics.py`, without importing `skfolio` at module import time.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
import math
from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd
from scipy import stats

try:
    from overfit_metrics import OverfitDecision
except Exception:  # pragma: no cover - fallback when skfolio is not installed
    @dataclass(frozen=True)
    class OverfitDecision:  # type: ignore[no-redef]
        dsr: float
        pbo: float
        is_sharpe: float
        oos_sharpe: float
        retention_ratio: float
        random_null_sharpe_p95: float
        random_null_sharpe_mean: float
        random_null_percentile: float
        n_trials: int
        passed: bool
        reasons: list[str]
        valid: bool = True

        def as_dict(self) -> dict:
            return asdict(self)


TRADING_DAYS = 252.0
DSR_THRESHOLD = 0.95
PBO_THRESHOLD = 0.30
RETENTION_THRESHOLD = 0.50


def _clean_returns(returns: Iterable[float] | pd.Series | np.ndarray) -> np.ndarray:
    arr = np.asarray(returns, dtype=float).reshape(-1)
    return arr[np.isfinite(arr)]


def periodic_sharpe(returns: Iterable[float] | pd.Series | np.ndarray) -> float:
    arr = _clean_returns(returns)
    if len(arr) < 3:
        return 0.0
    vol = arr.std(ddof=1)
    if not np.isfinite(vol) or vol <= 1e-15:
        return 0.0
    return float(arr.mean() / vol)


def annualized_sharpe(returns: Iterable[float] | pd.Series | np.ndarray) -> float:
    return float(periodic_sharpe(returns) * math.sqrt(TRADING_DAYS))


def deflated_sharpe_ratio(
    returns: Iterable[float] | pd.Series | np.ndarray,
    n_trials: int,
) -> float:
    """López de Prado Deflated Sharpe Ratio probability."""
    arr = _clean_returns(returns)
    n = max(int(n_trials), 1)
    if len(arr) < 8:
        return 0.0
    sr = periodic_sharpe(arr)
    t = len(arr)
    gamma3 = float(stats.skew(arr, bias=False))
    gamma4 = float(stats.kurtosis(arr, fisher=False, bias=False))
    if not np.isfinite(gamma3):
        gamma3 = 0.0
    if not np.isfinite(gamma4) or gamma4 <= 0:
        gamma4 = 3.0

    variance_term = 1.0 - gamma3 * sr + ((gamma4 - 1.0) / 4.0) * sr * sr
    sigma_sr = math.sqrt(max(variance_term, 1e-12) / max(t - 1, 1))
    sigma_noise = math.sqrt(1.0 / max(t - 1, 1))
    euler_gamma = 0.5772156649015329
    if n <= 1:
        benchmark_sr = 0.0
    else:
        z1 = stats.norm.ppf(1.0 - 1.0 / n)
        z2 = stats.norm.ppf(1.0 - 1.0 / (n * math.e))
        benchmark_sr = sigma_noise * ((1.0 - euler_gamma) * z1 + euler_gamma * z2)
    if sigma_sr <= 0 or not np.isfinite(sigma_sr):
        return 0.0
    return float(stats.norm.cdf((sr - benchmark_sr) / sigma_sr))


def _load_qlib_net_returns(path: Path) -> tuple[pd.Series, pd.Series | None]:
    df = pd.read_csv(path)
    if "return" not in df.columns:
        raise ValueError(f"Qlib report {path} is missing required 'return' column")
    gross = pd.to_numeric(df["return"], errors="coerce").fillna(0.0)
    if "cost" in df.columns:
        cost = pd.to_numeric(df["cost"], errors="coerce").fillna(0.0)
        net = gross - cost
    else:
        net = gross
    bench = pd.to_numeric(df["bench"], errors="coerce").fillna(0.0) if "bench" in df.columns else None
    return net.astype(float), bench


def _random_exposure_null(
    base_returns: np.ndarray,
    n_runs: int = 500,
    seed: int = 734004,
    block_size: int = 21,
) -> dict[str, float]:
    """Seeded random long/cash exposure null on the holdout calendar."""
    arr = _clean_returns(base_returns)
    if len(arr) < 8 or n_runs <= 0:
        return {"mean": 0.0, "p95": 0.0, "sharpes": []}
    rng = np.random.default_rng(seed)
    n_blocks = max(1, math.ceil(len(arr) / max(1, block_size)))
    sharpes = np.empty(n_runs, dtype=float)
    for idx in range(n_runs):
        block_weights = rng.uniform(0.0, 1.0, size=n_blocks)
        exposure = np.repeat(block_weights, block_size)[: len(arr)]
        sharpes[idx] = annualized_sharpe(arr * exposure)
    return {
        "mean": float(np.mean(sharpes)),
        "p95": float(np.percentile(sharpes, 95)),
        "sharpes": sharpes,
    }


def evaluate_upstream_qlib(
    root: str | Path,
    n_trials: int,
    random_runs: int = 500,
    seed: int = 734004,
) -> tuple[OverfitDecision, dict[str, pd.DataFrame], dict]:
    """Audit Session 2 Qlib validation and locked-holdout backtest reports."""
    repo_root = Path(root).resolve()
    val_path = repo_root / "02_qlib_rd_loop/results/validation_qlib_backtest_report.csv"
    ho_path = repo_root / "02_qlib_rd_loop/results/holdout_qlib_backtest_report.csv"
    if not val_path.exists():
        raise FileNotFoundError(f"missing Qlib validation backtest report: {val_path}")
    if not ho_path.exists():
        raise FileNotFoundError(f"missing Qlib holdout backtest report: {ho_path}")

    val_net, _ = _load_qlib_net_returns(val_path)
    ho_net, ho_bench = _load_qlib_net_returns(ho_path)

    val_sharpe = annualized_sharpe(val_net)
    holdout_sharpe = annualized_sharpe(ho_net)
    retention_ratio = float(holdout_sharpe / val_sharpe) if val_sharpe > 1e-12 else 0.0

    effective_trials = max(int(n_trials), 1)
    dsr = deflated_sharpe_ratio(ho_net, n_trials=effective_trials)
    combined_dsr = deflated_sharpe_ratio(np.concatenate([val_net.to_numpy(), ho_net.to_numpy()]), n_trials=effective_trials)

    null_base = ho_bench.to_numpy() if ho_bench is not None and len(ho_bench) == len(ho_net) else ho_net.to_numpy()
    null_stats = _random_exposure_null(null_base, n_runs=random_runs, seed=seed)
    null_sharpes = null_stats["sharpes"]
    null_pct = float(np.mean(null_sharpes < holdout_sharpe)) if len(null_sharpes) > 0 else 0.0

    # Qlib exports a single selected strategy curve rather than a multi-variant CSCV matrix.
    # Use a conservative retention proxy and document it explicitly in metadata.
    pbo = 0.0 if (holdout_sharpe > 0.0 and retention_ratio >= RETENTION_THRESHOLD) else 1.0

    reasons: list[str] = []
    if dsr < DSR_THRESHOLD:
        reasons.append(f"DSR {dsr:.4f} < {DSR_THRESHOLD:.3f} (n_trials={effective_trials})")
    if pbo > PBO_THRESHOLD:
        reasons.append(f"PBO {pbo:.4f} > {PBO_THRESHOLD:.3f}")
    if retention_ratio < RETENTION_THRESHOLD:
        reasons.append(f"locked-holdout retention {retention_ratio:.2%} < {RETENTION_THRESHOLD:.0%}")
    if holdout_sharpe <= 0.0:
        reasons.append(f"locked-holdout Sharpe {holdout_sharpe:.4f} <= 0.0")

    decision = OverfitDecision(
        dsr=dsr,
        pbo=pbo,
        is_sharpe=val_sharpe,
        oos_sharpe=holdout_sharpe,
        retention_ratio=retention_ratio,
        random_null_sharpe_p95=float(null_stats["p95"]),
        random_null_sharpe_mean=float(null_stats["mean"]),
        random_null_percentile=null_pct,
        n_trials=effective_trials,
        passed=len(reasons) == 0,
        reasons=reasons,
        valid=True,
    )

    summary_df = pd.DataFrame(
        [
            {
                "signal_source": "qlib",
                "val_rows": len(val_net),
                "holdout_rows": len(ho_net),
                "val_sharpe": val_sharpe,
                "holdout_sharpe": holdout_sharpe,
                "retention_ratio": retention_ratio,
                "holdout_dsr": dsr,
                "combined_dsr": combined_dsr,
                "n_trials": effective_trials,
                "passed": decision.passed,
            }
        ]
    )
    metadata = {
        "mode": "upstream_qlib_audit",
        "signal_source": "qlib",
        "validation_report": str(val_path),
        "holdout_report": str(ho_path),
        "validation_rows": len(val_net),
        "holdout_rows": len(ho_net),
        "val_sharpe": val_sharpe,
        "holdout_sharpe": holdout_sharpe,
        "retention_ratio": retention_ratio,
        "combined_dsr": combined_dsr,
        "pbo_method": "single_curve_retention_proxy",
        "market_data_provenance": "qlib_backtest_reports",
    }
    return decision, {"qlib_audit_summary": summary_df}, metadata
