"""Hostile multiple-testing and overfit metrics.

Implements the auditor-side variants of López de Prado's Deflated Sharpe Ratio,
CPCV Probability of Backtest Overfitting, and a seeded random-entry null
benchmark.  The functions are deliberately dependency-light and operate on simple
arrays so they can audit upstream research artifacts without importing upstream
strategy code.
"""

from __future__ import annotations

from dataclasses import dataclass, asdict
import math
from typing import Callable, Iterable

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.base import clone

from skfolio.model_selection import CombinatorialPurgedCV, WalkForward, cross_val_predict

TRADING_DAYS = 252.0


@dataclass(frozen=True)
class OverfitDecision:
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


def clean_returns(returns: Iterable[float] | pd.Series | np.ndarray) -> np.ndarray:
    arr = np.asarray(returns, dtype=float).reshape(-1)
    return arr[np.isfinite(arr)]


def periodic_sharpe(returns: Iterable[float] | pd.Series | np.ndarray) -> float:
    arr = clean_returns(returns)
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
    """López de Prado Deflated Sharpe Ratio probability.

    Uses the observed periodic Sharpe, sample skewness and kurtosis, and the
    expected maximum noise Sharpe implied by the cumulative number of trials.
    The implementation follows the standard PSR/DSR variance expression:

    Var(SR_hat) approximately `(1 - gamma3*SR + ((gamma4 - 1)/4)*SR^2)/(T-1)`.
    """
    arr = clean_returns(returns)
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
    # Expected maximum of N approximately independent Gaussian trial Sharpes.
    if n <= 1:
        # With a single trial there is no selection bias; the noise benchmark is
        # the zero-Sharpe null rather than the undefined quantile at probability 0.
        benchmark_sr = 0.0
    else:
        z1 = stats.norm.ppf(1.0 - 1.0 / n)
        z2 = stats.norm.ppf(1.0 - 1.0 / (n * math.e))
        benchmark_sr = sigma_noise * ((1.0 - euler_gamma) * z1 + euler_gamma * z2)
    if sigma_sr <= 0 or not np.isfinite(sigma_sr):
        return 0.0
    return float(stats.norm.cdf((sr - benchmark_sr) / sigma_sr))


def momentum_weight_matrix(
    returns: pd.DataFrame,
    lookback: int = 63,
    volatility_window: int = 21,
    long_only: bool = True,
) -> pd.DataFrame:
    """Causal cross-sectional momentum weights.

    Scores at timestamp t only use returns observed up to t.  Portfolio P&L must
    apply these weights shifted by one row so the position earns the next bar.
    """
    lookback = int(max(2, lookback))
    volatility_window = int(max(2, volatility_window))
    mean = returns.rolling(lookback, min_periods=max(2, lookback // 2)).mean()
    vol = returns.rolling(volatility_window, min_periods=max(2, volatility_window // 2)).std()
    score = mean / vol.replace(0.0, np.nan)
    if long_only:
        score = score.clip(lower=0.0)
    denom = score.abs().sum(axis=1).replace(0.0, np.nan)
    weights = score.div(denom, axis=0).fillna(0.0)
    # If all scores are zero after sign clipping, hold cash rather than fabricate exposure.
    return weights.astype(float)


def strategy_returns_from_weights(returns: pd.DataFrame, weights: pd.DataFrame) -> pd.Series:
    aligned_returns, aligned_weights = returns.align(weights, join="inner", axis=0)
    aligned_returns = aligned_returns[aligned_weights.columns]
    pnl = (aligned_weights.shift(1).fillna(0.0) * aligned_returns).sum(axis=1)
    pnl.name = "strategy_return"
    return pnl


def momentum_strategy_returns(returns: pd.DataFrame, lookback: int) -> pd.Series:
    return strategy_returns_from_weights(returns, momentum_weight_matrix(returns, lookback=lookback))


def cpcv_performance_matrix(
    returns: pd.DataFrame,
    lookbacks: Iterable[int] = (21, 42, 63, 126, 189),
    n_folds: int = 8,
    n_test_folds: int = 2,
    purged_size: int = 5,
    embargo_size: int = 2,
) -> tuple[pd.DataFrame, pd.DataFrame, CombinatorialPurgedCV]:
    """Return in-sample and out-of-sample Sharpe matrices for CPCV splits.

    Rows are CPCV splits and columns are strategy variants.  This is the matrix
    representation needed for combinatorially symmetric cross-validation/PBO;
    it intentionally does not train on future test rows.
    """
    lookbacks = tuple(int(x) for x in lookbacks)
    cv = CombinatorialPurgedCV(
        n_folds=n_folds,
        n_test_folds=n_test_folds,
        purged_size=purged_size,
        embargo_size=embargo_size,
    )
    strategy_pnl = {
        f"momentum_{lb}": momentum_strategy_returns(returns, lb)
        for lb in lookbacks
    }
    is_rows: list[list[float]] = []
    oos_rows: list[list[float]] = []
    split_ids: list[str] = []
    for split_id, (train_idx, test_idx_list) in enumerate(cv.split(returns)):
        test_idx = np.sort(np.concatenate(test_idx_list))
        train_idx = np.asarray(train_idx, dtype=int)
        test_idx = np.asarray(test_idx, dtype=int)
        if len(train_idx) < 20 or len(test_idx) < 10:
            continue
        split_ids.append(str(split_id))
        is_row = []
        oos_row = []
        for pnl in strategy_pnl.values():
            is_row.append(annualized_sharpe(pnl.iloc[train_idx]))
            oos_row.append(annualized_sharpe(pnl.iloc[test_idx]))
        is_rows.append(is_row)
        oos_rows.append(oos_row)
    columns = list(strategy_pnl)
    return (
        pd.DataFrame(is_rows, index=split_ids, columns=columns),
        pd.DataFrame(oos_rows, index=split_ids, columns=columns),
        cv,
    )


def probability_of_backtest_overfitting(
    in_sample: pd.DataFrame,
    out_of_sample: pd.DataFrame,
) -> tuple[float, pd.DataFrame]:
    """Compute CSCV/PBO from matched IS/OOS performance matrices.

    For each split, select the best in-sample variant and compute its relative
    out-of-sample rank.  A below-median OOS rank is an overfit failure.  The PBO
    is the fraction of such failures across combinations.
    """
    common_index = in_sample.index.intersection(out_of_sample.index)
    is_df = in_sample.loc[common_index].astype(float)
    oos_df = out_of_sample.loc[common_index, is_df.columns].astype(float)
    rows = []
    failures = []
    for split in common_index:
        best_strategy = is_df.loc[split].idxmax()
        oos_values = oos_df.loc[split].astype(float)
        # Competition-style descending rank has best=1 and worst=N.  Convert it
        # to a better-is-larger rank score, then use the CSCV r/(N+1) scaling so
        # the median strategy sits exactly at the zero-logit boundary.
        descending_rank = oos_values.rank(method="average", ascending=False)[best_strategy]
        better_is_larger_rank = len(oos_values) - float(descending_rank) + 1.0
        relative_rank = better_is_larger_rank / (len(oos_values) + 1.0)
        relative_rank = min(max(relative_rank, 1e-9), 1.0 - 1e-9)
        logit = math.log(relative_rank / (1.0 - relative_rank))
        failure = bool(logit < 0.0)
        failures.append(failure)
        rows.append(
            {
                "split": split,
                "best_in_sample": best_strategy,
                "in_sample_sharpe": float(is_df.loc[split, best_strategy]),
                "oos_sharpe": float(oos_df.loc[split, best_strategy]),
                "oos_relative_rank": relative_rank,
                "logit": logit,
                "overfit_failure": failure,
            }
        )
    pbo = float(np.mean(failures)) if failures else 1.0
    return pbo, pd.DataFrame(rows).set_index("split") if rows else pd.DataFrame()


def random_entry_null_benchmark(
    returns: pd.DataFrame,
    n_runs: int = 500,
    seed: int = 734003,
    rebalance_every: int = 21,
) -> dict[str, float | list[float]]:
    """Seeded random-entry long-only null benchmark.

    Random entries are Dirichlet long-only allocations changed only on scheduled
    rebalancing dates; between those dates positions drift with asset returns.
    This separates allocation skill from the trivial fact that any diversified
    long portfolio may capture beta without implying cost-free daily resetting.
    """
    rng = np.random.default_rng(seed)
    values = returns.fillna(0.0).to_numpy(dtype=float)
    n_obs, n_assets = values.shape
    sharpes: list[float] = []
    rebalance_every = max(1, int(rebalance_every))
    for _ in range(int(n_runs)):
        pnl = np.zeros(n_obs)
        position = np.zeros(n_assets)
        for t in range(n_obs):
            if t % rebalance_every == 0:
                position = rng.dirichlet(np.ones(n_assets))
            if t > 0:
                portfolio_return = float(np.dot(position, values[t]))
                pnl[t] = portfolio_return
                if abs(1.0 + portfolio_return) > 1e-12:
                    position = position * (1.0 + values[t]) / (1.0 + portfolio_return)
                else:
                    position = np.zeros_like(position)
        sharpes.append(annualized_sharpe(pnl))
    arr = np.asarray(sharpes, dtype=float)
    return {
        "mean": float(arr.mean()),
        "p50": float(np.quantile(arr, 0.50)),
        "p95": float(np.quantile(arr, 0.95)),
        "p99": float(np.quantile(arr, 0.99)),
        "max": float(arr.max()),
        "sharpes": sharpes,
    }


def null_percentile(observed: float, null_sharpes: Iterable[float]) -> float:
    arr = np.asarray(list(null_sharpes), dtype=float)
    if arr.size == 0:
        return 0.0
    return float((arr <= observed).mean())


def walkforward_is_oos_sharpe(
    returns: pd.DataFrame,
    lookback: int = 63,
    train_size: int = 252,
    test_size: int = 63,
) -> tuple[float, float, pd.Series]:
    """Compute causal IS/OOS Sharpe using skfolio WalkForward boundaries."""
    pnl = momentum_strategy_returns(returns, lookback)
    cv = WalkForward(test_size=test_size, train_size=train_size, purged_size=2)
    is_values: list[float] = []
    oos_values: list[float] = []
    oos_parts: list[pd.Series] = []
    for train_idx, test_idx in cv.split(returns):
        if len(train_idx) < 20 or len(test_idx) < 5:
            continue
        is_values.append(annualized_sharpe(pnl.iloc[train_idx]))
        oos_values.append(annualized_sharpe(pnl.iloc[test_idx]))
        oos_parts.append(pnl.iloc[test_idx])
    if not is_values or not oos_values:
        return 0.0, 0.0, pd.Series(dtype=float)
    combined = pd.concat(oos_parts).sort_index()
    combined = combined[~combined.index.duplicated(keep="last")]
    return float(np.mean(is_values)), float(np.mean(oos_values)), combined


def evaluate_overfit_gate(
    returns: pd.DataFrame,
    candidate_returns: pd.Series,
    n_trials: int,
    lookbacks: Iterable[int] = (21, 42, 63, 126, 189),
    random_runs: int = 500,
) -> tuple[OverfitDecision, dict[str, pd.DataFrame]]:
    """Run DSR, CPCV/PBO, retention and random-null gate evaluation."""
    candidate = pd.Series(candidate_returns).replace([np.inf, -np.inf], np.nan).dropna()
    effective_trials = max(int(n_trials), 1)
    dsr = deflated_sharpe_ratio(candidate, n_trials=effective_trials)
    is_sharpe, oos_sharpe, walkforward_oos = walkforward_is_oos_sharpe(returns)
    retention = float(oos_sharpe / is_sharpe) if abs(is_sharpe) > 1e-12 else 0.0
    is_perf, oos_perf, _ = cpcv_performance_matrix(returns, lookbacks=lookbacks)
    pbo, pbo_details = probability_of_backtest_overfitting(is_perf, oos_perf)
    null_returns = returns.loc[walkforward_oos.index] if len(walkforward_oos) else returns
    null = random_entry_null_benchmark(null_returns, n_runs=random_runs)
    percentile = null_percentile(oos_sharpe, null["sharpes"])

    reasons: list[str] = []
    if dsr < 0.95:
        reasons.append(f"DSR {dsr:.3f} below 0.950 after N_trials={effective_trials}")
    if pbo > 0.30:
        reasons.append(f"PBO {pbo:.3f} above 0.300 across CPCV paths")
    if oos_sharpe < 0.5 * is_sharpe:
        reasons.append(
            f"OOS Sharpe retention {retention:.1%} below 50% (IS {is_sharpe:.2f}, OOS {oos_sharpe:.2f})"
        )
    passed = not reasons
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
        passed=bool(passed),
        reasons=reasons,
    )
    artifacts = {
        "cpcv_in_sample": is_perf,
        "cpcv_out_of_sample": oos_perf,
        "pbo_details": pbo_details,
        "walkforward_oos_returns": walkforward_oos.to_frame("return"),
    }
    return decision, artifacts


def skfolio_cpcv_population_sharpes(estimator, returns: pd.DataFrame, n_folds: int = 5, n_test_folds: int = 2) -> list[float]:
    """Run an estimator through skfolio CPCV and return recombined-path Sharpes.

    This is a direct use of skfolio's CPCV machinery and is used as an allocator
    robustness diagnostic.  The gate's PBO matrix above remains model-agnostic
    so upstream black-box strategies can be audited without exposing sklearn
    estimators.
    """
    cv = CombinatorialPurgedCV(n_folds=n_folds, n_test_folds=n_test_folds, purged_size=3, embargo_size=1)
    population = cross_val_predict(clone(estimator), returns, cv=cv, n_jobs=1)
    return [float(portfolio.annualized_sharpe_ratio) for portfolio in population]
