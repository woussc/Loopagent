from __future__ import annotations

import math
from collections.abc import Iterable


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
