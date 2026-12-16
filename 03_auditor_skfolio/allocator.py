"""Portfolio and tail-risk optimization loop built directly on skfolio."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, asdict
from typing import Callable

import numpy as np
import pandas as pd
from sklearn.base import clone

from skfolio import RiskMeasure
from skfolio.optimization import (
    DistributionallyRobustCVaR,
    HierarchicalRiskParity,
    InverseVolatility,
    MeanRisk,
    NestedClustersOptimization,
    ObjectiveFunction,
)
from skfolio.prior import SyntheticData

TRADING_DAYS = 252.0


@dataclass(frozen=True)
class AllocatorSpec:
    name: str
    factory: Callable[[], object]
    description: str


@dataclass
class AllocationAudit:
    allocator: str
    sharpe: float
    annualized_return: float
    annualized_volatility: float
    max_drawdown: float
    cvar_95: float
    turnover_annualized: float
    cost_drag_annualized: float
    net_sharpe_after_cost: float
    average_leverage: float
    crisis_2020_sharpe: float
    crisis_2022_sharpe: float
    synthetic_stress_cvar_95: float
    synthetic_factor_shock_cvar_95: float
    cpcv_path_sharpes: list[float]
    passed: bool
    diagnostics: list[str]

    def as_dict(self) -> dict:
        return asdict(self)


def allocator_universe() -> dict[str, AllocatorSpec]:
    def nco_factory():
        # CVaR inside the clusters makes NCO tail-aware while retaining the
        # graph-based outer allocation.  Defaults are deliberately used where
        # possible so the audit tracks upstream skfolio behavior.
        return NestedClustersOptimization(
            inner_estimator=MeanRisk(
                objective_function=ObjectiveFunction.MINIMIZE_RISK,
                risk_measure=RiskMeasure.CVAR,
            )
        )

    return {
        "inverse_volatility": AllocatorSpec(
            name="inverse_volatility",
            factory=InverseVolatility,
            description="Inverse volatility long-only baseline",
        ),
        "hierarchical_risk_parity": AllocatorSpec(
            name="hierarchical_risk_parity",
            factory=HierarchicalRiskParity,
            description="Hierarchical Risk Parity clustering allocator",
        ),
        "nested_clusters_cvar": AllocatorSpec(
            name="nested_clusters_cvar",
            factory=nco_factory,
            description="Nested Clusters Optimization with minimum-CVaR inner estimator",
        ),
        "distributionally_robust_cvar": AllocatorSpec(
            name="distributionally_robust_cvar",
            factory=lambda: DistributionallyRobustCVaR(cvar_beta=0.95, wasserstein_ball_radius=0.02),
            description="Distributionally robust CVaR with Wasserstein ambiguity set",
        ),
    }


def annualized_sharpe(returns: pd.Series | np.ndarray) -> float:
    arr = np.asarray(returns, dtype=float)
    arr = arr[np.isfinite(arr)]
    if len(arr) < 3:
        return 0.0
    vol = arr.std(ddof=1)
    if vol <= 1e-15:
        return 0.0
    return float(arr.mean() / vol * np.sqrt(TRADING_DAYS))


def annualized_volatility(returns: pd.Series | np.ndarray) -> float:
    arr = np.asarray(returns, dtype=float)
    arr = arr[np.isfinite(arr)]
    return float(arr.std(ddof=1) * np.sqrt(TRADING_DAYS)) if len(arr) > 2 else 0.0


def max_drawdown(returns: pd.Series | np.ndarray) -> float:
    arr = np.asarray(returns, dtype=float)
    arr = arr[np.isfinite(arr)]
    if len(arr) == 0:
        return 0.0
    equity = np.cumprod(1.0 + arr)
    peak = np.maximum.accumulate(equity)
    return float(np.min(equity / peak - 1.0))


def empirical_cvar(returns: pd.Series | np.ndarray, beta: float = 0.95) -> float:
    arr = np.asarray(returns, dtype=float)
    arr = arr[np.isfinite(arr)]
    if len(arr) == 0:
        return 0.0
    cutoff = np.quantile(arr, 1.0 - beta)
    tail = arr[arr <= cutoff]
    if len(tail) == 0:
        return float(cutoff)
    return float(tail.mean())


def causal_momentum_signals(
    ohlcv: pd.DataFrame,
    momentum_window: int = 20,
    volatility_window: int = 20,
) -> pd.Series:
    """Point-in-time causal momentum signal for one asset OHLCV frame.

    Index t depends only on rows `<= t`; no centered, backward-filled, or future
    rolling operation is used.  This is the invariant exercised by the leakage
    red-team tests.
    """
    frame = ohlcv.sort_index().astype(float)
    close = frame["close"]
    volume = frame.get("volume", pd.Series(1.0, index=frame.index)).replace(0.0, np.nan).ffill()
    returns = close.pct_change(fill_method=None)
    momentum = close.pct_change(momentum_window, fill_method=None)
    vol = returns.rolling(volatility_window, min_periods=max(2, volatility_window // 2)).std()
    volume_ratio = volume / volume.rolling(volatility_window, min_periods=2).mean()
    raw = momentum / vol.replace(0.0, np.nan)
    signal = (raw * volume_ratio.clip(0.5, 1.5)).replace([np.inf, -np.inf], np.nan).fillna(0.0)
    signal.name = "signal"
    return signal.astype(float)


def point_in_time_inverse_vol_weights(prices: pd.DataFrame, as_of, min_history: int = 30) -> np.ndarray:
    """Compute inverse-vol weights using only rows up to and including `as_of`."""
    history = prices.loc[prices.index <= as_of].tail(min_history + 1)
    rets = history.pct_change(fill_method=None).dropna(how="any")
    if len(rets) < 5:
        return np.zeros(prices.shape[1], dtype=float)
    vol = rets.std(ddof=1).replace(0.0, np.nan).to_numpy(dtype=float)
    inv = np.where(np.isfinite(vol) & (vol > 0), 1.0 / vol, 0.0)
    total = inv.sum()
    if total <= 0:
        return np.zeros_like(inv)
    return inv / total


def point_in_time_causal_ohlcv_weights(ohlcv: pd.DataFrame, as_of) -> np.ndarray:
    """Compute `[risky, cash]` weights from one causal OHLCV history.

    The calculation intentionally consumes open/high/low/close/volume-shaped
    data rather than only a close matrix so the future-mutation red-team covers
    the full row schema used by upstream research loops.
    """
    history = ohlcv.loc[ohlcv.index <= as_of].sort_index().astype(float).tail(60)
    if len(history) < 25:
        return np.array([0.0, 1.0], dtype=np.float64)
    close = history["close"]
    returns = close.pct_change(fill_method=None)
    realized_vol = returns.rolling(20, min_periods=10).std().iloc[-1]
    range_pct = ((history["high"] - history["low"]) / close.replace(0.0, np.nan)).rolling(10, min_periods=5).mean().iloc[-1]
    volume = history["volume"].replace(0.0, np.nan).ffill()
    volume_pressure = (volume / volume.rolling(20, min_periods=10).mean()).clip(0.5, 1.5).iloc[-1]
    risk_cost = 50.0 * max(float(realized_vol), 0.0) + 25.0 * max(float(range_pct), 0.0)
    risky = float(np.clip(volume_pressure / (1.0 + risk_cost), 0.0, 1.0))
    return np.array([risky, 1.0 - risky], dtype=np.float64)


def apply_vol_target_and_half_kelly(
    weights: np.ndarray,
    train_returns: pd.DataFrame,
    target_volatility: float = 0.10,
    max_leverage: float = 1.0,
) -> tuple[np.ndarray, dict[str, float]]:
    """Scale long-only weights by 10% vol targeting and a half-Kelly leverage cap.

    The un-invested remainder is cash.  Half-Kelly is computed from the training
    window only: `f* = 0.5 * mu_p / sigma_p^2`, capped at `max_leverage`; vol
    targeting can reduce but never increase leverage beyond that cap.
    """
    w = np.asarray(weights, dtype=float).copy()
    w[~np.isfinite(w)] = 0.0
    w = np.maximum(w, 0.0)
    if w.sum() > 0:
        w = w / w.sum()
    if len(train_returns) < 10 or w.sum() <= 0:
        return np.zeros_like(w), {"leverage": 0.0, "raw_volatility": 0.0, "half_kelly_cap": 0.0}

    mu_vector = train_returns.mean().to_numpy(dtype=float) * TRADING_DAYS
    cov = train_returns.cov().to_numpy(dtype=float) * TRADING_DAYS
    port_mu = float(np.dot(w, mu_vector))
    port_var = float(w @ cov @ w)
    raw_vol = max(port_var, 0.0) ** 0.5
    if raw_vol <= 1e-12:
        return np.zeros_like(w), {"leverage": 0.0, "raw_volatility": 0.0, "half_kelly_cap": 0.0}

    if port_mu <= 0 or port_var <= 0:
        half_kelly_cap = 0.0
    else:
        half_kelly_cap = min(max_leverage, max(0.0, 0.5 * port_mu / max(port_var, 1e-12)))
    vol_scale = min(max_leverage, target_volatility / raw_vol)
    leverage = min(vol_scale, half_kelly_cap)
    scaled = w * leverage
    return scaled, {
        "leverage": float(leverage),
        "raw_volatility": float(raw_vol),
        "half_kelly_cap": float(half_kelly_cap),
        "vol_scale": float(vol_scale),
    }


def fit_allocator_weights(estimator, train_returns: pd.DataFrame) -> np.ndarray:
    model = clone(estimator)
    model.fit(train_returns)
    weights = np.asarray(model.weights_, dtype=float)
    weights[~np.isfinite(weights)] = 0.0
    weights = np.maximum(weights, 0.0)
    total = weights.sum()
    if total <= 0:
        return np.ones(train_returns.shape[1], dtype=float) / train_returns.shape[1]
    return weights / total


def walkforward_allocate(
    returns: pd.DataFrame,
    estimator,
    train_window: int = 252,
    rebalance_every: int = 21,
    target_volatility: float = 0.10,
    cost_bps: float = 5.0,
) -> tuple[pd.Series, pd.DataFrame]:
    """Strictly causal rolling allocation loop with realistic position drift.

    At rebalance timestamp t the estimator is fitted on rows `< t`; the resulting
    target is applied from timestamp t onward.  Between scheduled rebalances,
    weights drift with realized asset returns rather than being silently reset
    each day, so turnover is charged only for actual trades at rebalance dates
    and no same-row or future return enters the fit.
    """
    returns = returns.sort_index().astype(float).dropna(how="any")
    n_obs = len(returns)
    values = returns.to_numpy(dtype=float)
    weights_path = pd.DataFrame(0.0, index=returns.index, columns=returns.columns)
    leverage_path = pd.Series(0.0, index=returns.index, name="leverage")
    # `position` is the actual start-of-day portfolio weight vector.  Between
    # scheduled rebalances it drifts with asset returns; resetting it only at
    # rebalance timestamps avoids implying cost-free daily rebalancing.
    position = np.zeros(returns.shape[1])
    gross_pnl = np.zeros(n_obs)
    net_pnl = np.zeros(n_obs)
    turnover = np.zeros(n_obs)
    cost_rate = float(cost_bps) / 10_000.0

    for t in range(n_obs):
        if t >= train_window and (t - train_window) % rebalance_every == 0:
            train = returns.iloc[max(0, t - train_window) : t]
            if len(train) >= max(40, train_window // 2):
                raw = fit_allocator_weights(estimator, train)
                scaled, _meta = apply_vol_target_and_half_kelly(
                    raw, train, target_volatility=target_volatility
                )
                turnover[t] = float(np.abs(scaled - position).sum())
                position = scaled.copy()
        weights_path.iloc[t] = position
        leverage_path.iloc[t] = float(np.abs(position).sum())
        gross_pnl[t] = float(np.dot(position, values[t]))
        net_pnl[t] = gross_pnl[t] - turnover[t] * cost_rate

        # Weights are fractions of net equity.  Fees paid on a rebalance reduce
        # the equity denominator, so using the gross denominator would understate
        # the next day's risky weights and the turnover needed to correct them.
        portfolio_return = net_pnl[t]
        if abs(1.0 + portfolio_return) > 1e-12:
            position = position * (1.0 + values[t]) / (1.0 + portfolio_return)
        else:
            position = np.zeros_like(position)

    net = net_pnl
    result = pd.Series(net, index=returns.index, name="net_return")
    diagnostics = weights_path.copy()
    diagnostics["turnover"] = turnover
    diagnostics["leverage"] = leverage_path
    diagnostics["gross_return"] = gross_pnl
    diagnostics["net_return"] = net
    return result, diagnostics


def slice_sharpe(returns: pd.Series, start: str, end: str) -> float:
    part = returns.loc[(returns.index >= pd.Timestamp(start)) & (returns.index <= pd.Timestamp(end))]
    return annualized_sharpe(part)


def synthetic_stress_metrics(
    weights: np.ndarray,
    returns: pd.DataFrame,
    n_samples: int = 1200,
    seed: int = 9034,
) -> dict[str, float]:
    """Use skfolio SyntheticData/Vine copula sampling plus deterministic factor shocks."""
    train = returns.tail(min(len(returns), 504)).astype(float)
    try:
        synthetic = SyntheticData(n_samples=n_samples, sample_args={"random_state": seed})
        synthetic.fit(train)
        scenarios = np.asarray(synthetic.return_distribution_.returns, dtype=float)
    except Exception:
        rng = np.random.default_rng(seed)
        mu = train.mean().to_numpy()
        cov = train.cov().to_numpy()
        scenarios = rng.multivariate_normal(mu, cov, size=n_samples)

    w = np.asarray(weights, dtype=float)
    base_pnl = scenarios @ w
    # Factor shock: high-volatility assets receive a persistent adverse common shock,
    # approximating a correlated liquidation regime rather than independently shocking noise.
    vol = train.std().to_numpy(dtype=float)
    high_beta = vol >= np.median(vol)
    shocked = scenarios.copy()
    shocked[:, high_beta] -= 1.5 * vol[high_beta] / np.sqrt(TRADING_DAYS)
    shocked[:, ~high_beta] += 0.25 * vol[~high_beta] / np.sqrt(TRADING_DAYS)
    shock_pnl = shocked @ w
    return {
        "synthetic_stress_cvar_95": empirical_cvar(base_pnl, 0.95),
        "synthetic_factor_shock_cvar_95": empirical_cvar(shock_pnl, 0.95),
    }


def audit_allocator(
    name: str,
    estimator,
    returns: pd.DataFrame,
    quick: bool = False,
    cost_bps: float = 5.0,
) -> tuple[AllocationAudit, pd.Series, pd.DataFrame]:
    train_window = 126 if quick else 252
    rebalance_every = 10 if quick else 21
    pnl, path = walkforward_allocate(
        returns,
        estimator,
        train_window=train_window,
        rebalance_every=rebalance_every,
        target_volatility=0.10,
        cost_bps=cost_bps,
    )
    active = pnl.iloc[train_window + 1 :]
    gross = pd.Series(path["gross_return"], index=path.index).iloc[train_window + 1 :]
    turnover_series = pd.Series(path["turnover"], index=path.index)
    n_rebalances = max((turnover_series > 0).sum(), 1)
    years = max(len(active) / TRADING_DAYS, 1e-9)
    turnover_annualized = float(turnover_series.sum() / years)
    cost_drag = float((turnover_series * cost_bps / 10_000.0).sum() / years)

    final_train = returns.tail(min(len(returns), train_window))
    final_weights = fit_allocator_weights(estimator, final_train)
    scaled_final, _ = apply_vol_target_and_half_kelly(final_weights, final_train)
    stress = synthetic_stress_metrics(scaled_final, returns, n_samples=600 if quick else 1200)

    # Direct skfolio CPCV path diagnostics.  This is intentionally smaller than
    # the full rolling audit so hostile validation remains fast enough to run in CI.
    cpcv_sharpes: list[float] = []
    try:
        from skfolio.model_selection import CombinatorialPurgedCV, cross_val_predict

        tail = returns.tail(300 if quick else 500)
        cv = CombinatorialPurgedCV(n_folds=5, n_test_folds=2, purged_size=2, embargo_size=1)
        population = cross_val_predict(clone(estimator), tail, cv=cv, n_jobs=1)
        cpcv_sharpes = [float(p.annualized_sharpe_ratio) for p in population]
    except Exception as exc:
        cpcv_sharpes = []

    sharpe = annualized_sharpe(active)
    ann_ret = float(active.mean() * TRADING_DAYS)
    ann_vol = annualized_volatility(active)
    cvar = empirical_cvar(active, 0.95)
    mdd = max_drawdown(active)
    crisis_2020 = slice_sharpe(pnl, "2020-02-19", "2020-04-30")
    crisis_2022 = slice_sharpe(pnl, "2022-01-03", "2022-10-31")
    net_sharpe = annualized_sharpe(active)
    avg_leverage = float(pd.Series(path["leverage"], index=path.index).iloc[train_window + 1 :].mean())

    diagnostics: list[str] = []
    passed = True
    if not np.isfinite(sharpe) or sharpe <= 0:
        passed = False
        diagnostics.append("non-positive net Sharpe after transaction costs")
    if ann_vol > 0.13:
        diagnostics.append(f"volatility {ann_vol:.1%} exceeded 10% target tolerance")
    if stress["synthetic_factor_shock_cvar_95"] < -0.025:
        passed = False
        diagnostics.append(
            f"synthetic factor-shock daily CVaR {stress['synthetic_factor_shock_cvar_95']:.2%} below -2.50%"
        )
    if turnover_annualized > 20.0 and net_sharpe < 0.4:
        passed = False
        diagnostics.append(
            f"turnover {turnover_annualized:.1f}x/year too high for net edge (net Sharpe {net_sharpe:.2f})"
        )
    if crisis_2020 < -1.0 or crisis_2022 < -1.0:
        diagnostics.append(
            f"crisis regime weakness: 2020 Sharpe {crisis_2020:.2f}, 2022 Sharpe {crisis_2022:.2f}"
        )
    if not cpcv_sharpes:
        diagnostics.append("skfolio CPCV diagnostic unavailable")

    result = AllocationAudit(
        allocator=name,
        sharpe=float(sharpe),
        annualized_return=ann_ret,
        annualized_volatility=float(ann_vol),
        max_drawdown=float(mdd),
        cvar_95=float(cvar),
        turnover_annualized=turnover_annualized,
        cost_drag_annualized=cost_drag,
        net_sharpe_after_cost=float(net_sharpe),
        average_leverage=avg_leverage,
        crisis_2020_sharpe=float(crisis_2020),
        crisis_2022_sharpe=float(crisis_2022),
        synthetic_stress_cvar_95=float(stress["synthetic_stress_cvar_95"]),
        synthetic_factor_shock_cvar_95=float(stress["synthetic_factor_shock_cvar_95"]),
        cpcv_path_sharpes=cpcv_sharpes,
        passed=passed,
        diagnostics=diagnostics,
    )
    return result, pnl, path


def audit_allocator_pool(
    returns: pd.DataFrame,
    quick: bool = False,
    max_workers: int = 4,
) -> tuple[dict[str, AllocationAudit], dict[str, pd.Series], dict[str, pd.DataFrame]]:
    """Run all allocator audits in a worker pool."""
    specs = allocator_universe()
    audits: dict[str, AllocationAudit] = {}
    pnl: dict[str, pd.Series] = {}
    paths: dict[str, pd.DataFrame] = {}
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futures = {
            pool.submit(audit_allocator, name, spec.factory(), returns, quick): name
            for name, spec in specs.items()
        }
        for future in as_completed(futures):
            name = futures[future]
            audit, series, path = future.result()
            audits[name] = audit
            pnl[name] = series
            paths[name] = path
    return audits, pnl, paths
