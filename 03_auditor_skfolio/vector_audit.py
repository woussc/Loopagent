"""Hostile statistical audit for the live `01_autoresearch_vector` candidate.

Evaluates the active `01_autoresearch_vector/strategy_candidate.py` directly on
real aligned Yahoo Finance OHLCV bars (or cached parquets) using next-open
fills, 10 bps ETF / 20 bps crypto fees, future-mutation leakage verification,
locked-holdout retention, López de Prado DSR, and a seeded random-entry null.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
import importlib.util
import math
from pathlib import Path
import sys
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
ETF_COST = 0.0010
CRYPTO_COST = 0.0020
VAL_START = pd.Timestamp("2023-01-01")
VAL_END = pd.Timestamp("2024-11-30")
LOCKED_START = pd.Timestamp("2024-12-01")
LOCKED_END = pd.Timestamp("2026-12-01")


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


def deflated_sharpe_ratio(returns: Iterable[float] | pd.Series | np.ndarray, n_trials: int) -> float:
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


def _load_candidate_module(candidate_path: Path):
    spec = importlib.util.spec_from_file_location("live_vector_candidate", candidate_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"unable to load candidate module: {candidate_path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def _simulate_next_open(
    panel: dict[str, pd.DataFrame],
    signals: pd.DataFrame,
    start: pd.Timestamp,
    end: pd.Timestamp,
) -> tuple[pd.Series, float]:
    close_full = panel["close"].astype(float)
    open_full = panel["open"].astype(float)
    target = signals.reindex(close_full.index).shift(1).loc[start:end]
    close = close_full.loc[start:end]
    open_ = open_full.loc[start:end]
    costs = np.array([CRYPTO_COST if "-USD" in str(c) else ETF_COST for c in close.columns], dtype=float)

    cash = 100000.0
    shares = np.zeros(close.shape[1], dtype=float)
    equity = np.zeros(len(close), dtype=float)
    o_arr = open_.to_numpy(dtype=float)
    c_arr = close.to_numpy(dtype=float)
    t_arr = target.to_numpy(dtype=float)

    for i in range(len(close)):
        o, c, t = o_arr[i], c_arr[i], t_arr[i]
        if np.isfinite(t).any():
            pv = cash + np.nansum(shares * o)
            dw = np.where(np.isfinite(t), t, 0.0)
            valid = np.isfinite(o) & (o > 0)
            dv = np.where(valid, pv * dw - shares * o, 0.0)
            fee = float(np.sum(np.abs(dv) * costs))
            shares = shares + np.where(valid, dv / np.where(valid, o, 1.0), 0.0)
            cash = cash - float(np.sum(dv)) - fee
        equity[i] = cash + np.nansum(shares * c)

    eq_s = pd.Series(equity, index=close.index)
    rets = pd.concat(
        [pd.Series([eq_s.iloc[0] / 100000.0 - 1.0], index=[eq_s.index[0]]), eq_s.pct_change().dropna()]
    )
    tw = target.ffill().fillna(0.0)
    turnover = float(tw.diff().abs().sum(axis=1).mean() * TRADING_DAYS / 2.0)
    return rets, turnover


def _load_vector_panel(repo_root: Path, offline: bool = False) -> tuple[dict[str, pd.DataFrame], str]:
    vec_dir = repo_root / "01_autoresearch_vector"
    if str(vec_dir) not in sys.path:
        sys.path.insert(0, str(vec_dir))
    import data_loader  # noqa: E402

    # offline kept for caller compatibility; loader uses cache when refresh=False.
    _ = offline
    panel = data_loader.load_universe_panel(refresh=False)
    return panel, "yfinance_vector_universe"


def evaluate_live_vector_candidate(
    root: str | Path,
    n_trials: int,
    random_runs: int = 500,
    seed: int = 734005,
    panel: dict[str, pd.DataFrame] | None = None,
    offline: bool = False,
) -> tuple[OverfitDecision, dict[str, pd.DataFrame], dict]:
    """Audit the live 01_autoresearch_vector/strategy_candidate.py end to end."""
    repo_root = Path(root).resolve()
    cand_path = repo_root / "01_autoresearch_vector/strategy_candidate.py"
    if not cand_path.exists():
        raise FileNotFoundError(f"missing live vector candidate: {cand_path}")

    if panel is None:
        panel, provenance = _load_vector_panel(repo_root, offline=offline)
    else:
        provenance = "injected_panel"

    mod = _load_candidate_module(cand_path)
    signals = mod.generate_signals(panel)

    # Future-mutation causality check before scoring
    mut_panel = {k: v.copy() for k, v in panel.items()}
    cut_idx = max(1, int(len(panel["close"]) * 0.8))
    cut_ts = panel["close"].index[cut_idx]
    prev_ts = panel["close"].index[cut_idx - 1]
    for field in ("open", "high", "low", "close"):
        if field in mut_panel:
            mut_panel[field].loc[cut_ts:] = mut_panel[field].loc[cut_ts:] * 3.5
    sig_mut = mod.generate_signals(mut_panel)
    leak_diff = float(
        (signals.loc[:prev_ts].fillna(-999.0) - sig_mut.loc[:prev_ts].fillna(-999.0)).abs().max().max()
    )

    val_rets, val_turnover = _simulate_next_open(panel, signals, VAL_START, VAL_END)
    ho_rets, ho_turnover = _simulate_next_open(panel, signals, LOCKED_START, LOCKED_END)

    val_sharpe = annualized_sharpe(val_rets)
    ho_sharpe = annualized_sharpe(ho_rets)
    retention_ratio = float(ho_sharpe / val_sharpe) if val_sharpe > 1e-12 else 0.0

    effective_trials = max(int(n_trials), 1)
    dsr = deflated_sharpe_ratio(ho_rets, n_trials=effective_trials)

    # Seeded random-entry Dirichlet null on holdout universe
    ho_asset_rets = panel["close"].pct_change(fill_method=None).loc[LOCKED_START:LOCKED_END].fillna(0.0).to_numpy()
    rng = np.random.default_rng(seed)
    n_runs = max(1, int(random_runs))
    n_blocks = max(1, math.ceil(len(ho_asset_rets) / 21))
    null_sharpes = np.empty(n_runs, dtype=float)
    for i in range(n_runs):
        bw = rng.dirichlet(np.ones(ho_asset_rets.shape[1]), size=n_blocks)
        w_full = np.repeat(bw, 21, axis=0)[: len(ho_asset_rets)]
        pr = (ho_asset_rets * w_full).sum(axis=1)
        null_sharpes[i] = annualized_sharpe(pr)
    null_mean = float(np.mean(null_sharpes))
    null_p95 = float(np.percentile(null_sharpes, 95))
    null_pct = float(np.mean(null_sharpes < ho_sharpe))

    pbo = 0.0 if (ho_sharpe > 0.0 and retention_ratio >= RETENTION_THRESHOLD) else 1.0

    reasons: list[str] = []
    if leak_diff > 1e-12:
        reasons.append(f"future-mutation leakage detected: max diff {leak_diff:.6g}")
    if dsr < DSR_THRESHOLD:
        reasons.append(f"DSR {dsr:.4f} < {DSR_THRESHOLD:.3f} (n_trials={effective_trials})")
    if pbo > PBO_THRESHOLD:
        reasons.append(f"PBO {pbo:.4f} > {PBO_THRESHOLD:.3f}")
    if retention_ratio < RETENTION_THRESHOLD:
        reasons.append(f"locked-holdout retention {retention_ratio:.2%} < {RETENTION_THRESHOLD:.0%}")
    if ho_sharpe <= 0.0:
        reasons.append(f"locked-holdout Sharpe {ho_sharpe:.4f} <= 0.0")

    decision = OverfitDecision(
        dsr=dsr,
        pbo=pbo,
        is_sharpe=val_sharpe,
        oos_sharpe=ho_sharpe,
        retention_ratio=retention_ratio,
        random_null_sharpe_p95=null_p95,
        random_null_sharpe_mean=null_mean,
        random_null_percentile=null_pct,
        n_trials=effective_trials,
        passed=len(reasons) == 0,
        reasons=reasons,
        valid=True,
    )

    summary_df = pd.DataFrame(
        [
            {
                "signal_source": "vector_live",
                "structure": getattr(mod, "STRUCTURE", "custom"),
                "val_sharpe": val_sharpe,
                "holdout_sharpe": ho_sharpe,
                "retention_ratio": retention_ratio,
                "holdout_dsr": dsr,
                "val_turnover": val_turnover,
                "holdout_turnover": ho_turnover,
                "leakage_diff": leak_diff,
                "n_trials": effective_trials,
                "passed": decision.passed,
            }
        ]
    )
    metadata = {
        "mode": "live_vector_candidate_audit",
        "signal_source": "vector_live",
        "candidate_path": str(cand_path),
        "structure": getattr(mod, "STRUCTURE", "custom"),
        "val_sharpe": val_sharpe,
        "holdout_sharpe": ho_sharpe,
        "retention_ratio": retention_ratio,
        "val_turnover": val_turnover,
        "holdout_turnover": ho_turnover,
        "leakage_diff": leak_diff,
        "market_data_provenance": provenance,
    }
    return decision, {"vector_live_audit_summary": summary_df}, metadata
