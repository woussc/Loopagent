from __future__ import annotations

import math
from collections.abc import Iterable
from statistics import NormalDist


def probability_of_backtest_overfitting(trial_sharpes: Iterable[float]) -> float:
    """
    Lightweight PBO proxy: fraction of non-positive trials among finite trials.

    This is not a replacement for a combinatorially symmetric cross-validation PBO;
    it is a conservative CI-visible sanity statistic used until the full auditor lands.
    """
    vals = [float(x) for x in trial_sharpes if math.isfinite(float(x))]
    if not vals:
        return 1.0
    return sum(1 for x in vals if x <= 0.0) / len(vals)


def deflated_sharpe_ratio(
    best_sharpe: float,
    trial_sharpes: Iterable[float],
    return_count: int,
    skewness: float = 0.0,
    kurtosis: float = 3.0,
    periods_per_year: int = 252,
) -> float:
    """Bailey-Lopez de Prado style DSR probability using observed trial dispersion.

    Sharpes are supplied annualized; the test statistic is evaluated at the
    underlying return frequency. With fewer than two trials or returns there is
    no evidenced multiple-testing-adjusted skill, so the conservative value is 0.
    """
    trials = [float(x) / math.sqrt(periods_per_year) for x in trial_sharpes if math.isfinite(float(x))]
    n = len(trials)
    if n < 2 or int(return_count) < 2 or not math.isfinite(float(best_sharpe)):
        return 0.0
    sr = float(best_sharpe) / math.sqrt(periods_per_year)
    mean = sum(trials) / n
    variance = sum((x - mean) ** 2 for x in trials) / (n - 1)
    normal = NormalDist()
    if variance <= 0.0:
        sr0 = 0.0
    else:
        euler_mascheroni = 0.5772156649015329
        z1 = normal.inv_cdf(1.0 - 1.0 / n)
        z2 = normal.inv_cdf(1.0 - 1.0 / (n * math.e))
        sr0 = math.sqrt(variance) * ((1.0 - euler_mascheroni) * z1 + euler_mascheroni * z2)
    variance_adjustment = 1.0 - float(skewness) * sr + ((float(kurtosis) - 1.0) / 4.0) * sr * sr
    if not math.isfinite(variance_adjustment) or variance_adjustment <= 0.0:
        return 0.0
    statistic = (sr - sr0) * math.sqrt(int(return_count) - 1) / math.sqrt(variance_adjustment)
    if not math.isfinite(statistic):
        return 0.0
    return min(1.0, max(0.0, normal.cdf(statistic)))


def target_status(metrics: dict, sharpe_target: float = 0.8, pbo_max: float = 0.5) -> dict:
    sharpe = float(metrics.get("sharpe", 0.0) or 0.0)
    pbo = float(metrics.get("pbo", 1.0) if metrics.get("pbo") is not None else 1.0)
    return {
        "sharpe": sharpe,
        "pbo": pbo,
        "sharpe_target": sharpe_target,
        "pbo_max": pbo_max,
        "targets_met": sharpe >= sharpe_target and pbo <= pbo_max,
    }
