"""Deterministic AlphaEvolve-style mutation engine for the mutable candidate.

Only the region bounded by EVOLVE-BLOCK markers in strategy_candidate.py is
rewritten by the autonomous loop.  This module is outside the candidate and is
therefore part of the research harness, not the evaluated alpha.
"""

from __future__ import annotations

import copy
import pprint
import textwrap

import numpy as np

BASE_PARAMS = {
    "mom_lookback": 126,
    "rev_lookback": 5,
    "trend_window": 100,
    "carry_lookback": 189,
    "vol_window": 42,
    "regime_window": 150,
    "w_momentum": 1.0,
    "w_reversal": 0.0,
    "w_trend": 0.45,
    "w_avwap": 0.25,
    "w_carry": 0.0,
    "top_n": 7,
    "min_score": 0.0,
    "vol_target": 0.12,
    "max_gross": 1.0,
    "max_weight": 0.22,
    "smooth_span": 3,
    "regime_strength": 0.65,
    "regime_vol_cap": 0.30,
}

STABILITY_KEYS = (
    "mom_lookback",
    "trend_window",
    "vol_target",
    "w_momentum",
    "w_trend",
)

ARCHETYPES = [
    (
        "cross-sectional momentum core",
        {"w_momentum": 1.2, "w_reversal": 0.0, "w_trend": 0.35, "w_avwap": 0.1, "w_carry": 0.0, "top_n": 7},
    ),
    (
        "weekly AVWAP trend blend",
        {"w_momentum": 0.55, "w_reversal": 0.0, "w_trend": 0.45, "w_avwap": 0.85, "w_carry": 0.0, "top_n": 8},
    ),
    (
        "vol-targeted carry proxy",
        {"w_momentum": 0.35, "w_reversal": 0.0, "w_trend": 0.2, "w_avwap": 0.1, "w_carry": 1.15, "top_n": 6, "vol_target": 0.10},
    ),
    (
        "short-term mean reversion overlay",
        {"w_momentum": 0.55, "w_reversal": 0.8, "w_trend": 0.2, "w_avwap": 0.0, "w_carry": 0.0, "top_n": 9, "smooth_span": 2},
    ),
    (
        "regime-filtered momentum",
        {"w_momentum": 1.0, "w_reversal": 0.0, "w_trend": 0.75, "w_avwap": 0.2, "w_carry": 0.0, "top_n": 6, "regime_strength": 0.85},
    ),
]

MUTABLE_INT_RANGES = {
    "mom_lookback": (42, 252),
    "rev_lookback": (2, 15),
    "trend_window": (40, 220),
    "carry_lookback": (84, 315),
    "vol_window": (21, 84),
    "regime_window": (80, 252),
    "top_n": (4, 12),
    "smooth_span": (1, 8),
}
MUTABLE_FLOAT_RANGES = {
    "w_momentum": (0.0, 1.8),
    "w_reversal": (0.0, 1.2),
    "w_trend": (0.0, 1.3),
    "w_avwap": (0.0, 1.3),
    "w_carry": (0.0, 1.5),
    "min_score": (-0.15, 0.35),
    "vol_target": (0.07, 0.20),
    "max_gross": (0.65, 1.0),
    "max_weight": (0.12, 0.35),
    "regime_strength": (0.0, 1.0),
    "regime_vol_cap": (0.18, 0.45),
}


def mutate_params(base: dict, rng: np.random.Generator, n_mutations: int = 3) -> dict:
    p = copy.deepcopy(base)
    keys = list(MUTABLE_INT_RANGES) + list(MUTABLE_FLOAT_RANGES)
    chosen = rng.choice(keys, size=min(n_mutations, len(keys)), replace=False)
    for key in chosen:
        if key in MUTABLE_INT_RANGES:
            lo, hi = MUTABLE_INT_RANGES[key]
            factor = float(np.exp(rng.normal(0.0, 0.22)))
            p[key] = int(np.clip(round(int(p.get(key, BASE_PARAMS[key])) * factor), lo, hi))
        else:
            lo, hi = MUTABLE_FLOAT_RANGES[key]
            delta = float(rng.normal(0.0, 0.16 * (hi - lo)))
            p[key] = float(np.clip(float(p.get(key, BASE_PARAMS[key])) + delta, lo, hi))
    if all(float(p.get(k, 0.0)) <= 0.05 for k in ("w_momentum", "w_reversal", "w_trend", "w_avwap", "w_carry")):
        p["w_momentum"] = 0.8
    return p


def propose_candidate(trial_index: int, prior_rows: list[dict] | None = None, seed: int = 0) -> tuple[dict, str]:
    """Worker-A proposal: exploit validated incumbents, explore in early trials."""
    rng = np.random.default_rng(seed + trial_index * 1009)
    prior_rows = prior_rows or []
    if trial_index == 0:
        return copy.deepcopy(BASE_PARAMS), "baseline momentum/trend/AVWAP blend"

    if trial_index <= len(ARCHETYPES):
        name, overrides = ARCHETYPES[(trial_index - 1) % len(ARCHETYPES)]
        p = copy.deepcopy(BASE_PARAMS)
        p.update(overrides)
        return p, name

    invalidated_rounds = {
        str(r.get("round"))
        for r in prior_rows
        if r.get("event") == "round_status" and r.get("status") == "invalidated_methodology_bug"
    }

    def row_round(row: dict) -> str:
        if row.get("round"):
            return str(row["round"])
        return str(row.get("experiment_id", "")).split("-trial-", 1)[0]

    all_kept = [r for r in prior_rows if r.get("keep_or_discard") == "keep" and isinstance(r.get("params"), dict)]
    active_kept = [r for r in all_kept if row_round(r) not in invalidated_rounds]
    # An invalidated winner may seed the first corrected round, but once the
    # active round has a survivor it becomes the only valid exploitation incumbent.
    kept = active_kept or all_kept
    if kept:
        best = max(kept, key=lambda r: float(r.get("Val_Sharpe", -999.0)))
        p = mutate_params(best["params"], rng, n_mutations=3)
        changed = []
        for key in sorted(p):
            if key in best["params"] and p[key] != best["params"][key]:
                changed.append(f"{key} {best['params'][key]}→{p[key]}")
        detail = ", ".join(changed[:4]) or "no effective parameter change"
        return p, f"exploit best trial {best.get('experiment_id')}: mutate {detail}"

    name, overrides = ARCHETYPES[trial_index % len(ARCHETYPES)]
    p = copy.deepcopy(BASE_PARAMS)
    p.update(overrides)
    base_before = copy.deepcopy(p)
    p = mutate_params(p, rng, n_mutations=4)
    changed = []
    for key in sorted(p):
        if p[key] != base_before.get(key):
            changed.append(f"{key} {base_before.get(key)}→{p[key]}")
    detail = ", ".join(changed[:4]) or "archetype defaults"
    return p, f"explore mutated {name}: {detail}"


_TEMPLATE = '''"""Mutable strategy candidate.

The autonomous loop may rewrite only the code between EVOLVE-BLOCK markers.
Everything outside the markers is stable adapter code used by the frozen
evaluator. Signals are end-of-day target weights; execution is deliberately
left to evaluator.py, which shifts them by one bar and fills at the next open.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

# EVOLVE-BLOCK-START
HYPOTHESIS = @HYPOTHESIS@
PARAMS = @PARAMS@
STABILITY_PARAMS = @STABILITY@


def _xs_z(frame: pd.DataFrame) -> pd.DataFrame:
    mean = frame.mean(axis=1)
    std = frame.std(axis=1).replace(0.0, np.nan)
    z = frame.sub(mean, axis=0).div(std, axis=0)
    return z.clip(-2.5, 2.5).fillna(0.0)


def _weekly_avwap(high: pd.DataFrame, low: pd.DataFrame, close: pd.DataFrame, volume: pd.DataFrame) -> pd.DataFrame:
    typical = (high + low + close) / 3.0
    pv = typical * volume
    keys = close.index.to_period("W-SUN")
    cum_pv = pv.groupby(keys).cumsum()
    cum_vol = volume.replace(0.0, np.nan).groupby(keys).cumsum()
    avwap = cum_pv / cum_vol
    return avwap.ffill()


def generate_signals(data: dict[str, pd.DataFrame], params: dict | None = None) -> pd.DataFrame:
    """Return causal end-of-day target weights for every column in close.

    No negative indexing or forward-filled future information is used: every
    rolling, cumulative, and exponentially weighted operation at row t consumes
    only rows <= t.  The frozen evaluator shifts these weights by one bar.
    """
    p = dict(PARAMS)
    if params:
        p.update(params)

    close = data["close"].astype(float)
    high = data["high"].astype(float)
    low = data["low"].astype(float)
    volume = data["volume"].astype(float)
    tradable = data.get("tradable", pd.DataFrame(1.0, index=close.index, columns=close.columns)).astype(float)
    active = tradable.astype(bool)
    signal_close = close.where(active)
    signal_high = high.where(active)
    signal_low = low.where(active)
    signal_volume = volume.where(active)
    returns = signal_close.pct_change(fill_method=None)

    momentum = signal_close / signal_close.shift(int(p["mom_lookback"])) - 1.0
    reversal = -(signal_close / signal_close.shift(int(p["rev_lookback"])) - 1.0)
    trend = signal_close / signal_close.rolling(int(p["trend_window"]), min_periods=max(10, int(p["trend_window"]) // 2)).mean() - 1.0
    avwap = _weekly_avwap(signal_high, signal_low, signal_close, signal_volume)
    avwap_dev = signal_close / avwap - 1.0
    vol = returns.rolling(int(p["vol_window"]), min_periods=max(10, int(p["vol_window"]) // 2)).std() * np.sqrt(252.0)
    carry_proxy = (signal_close / signal_close.shift(int(p["carry_lookback"])) - 1.0) / vol.replace(0.0, np.nan)

    score = (
        float(p["w_momentum"]) * _xs_z(momentum)
        + float(p["w_reversal"]) * _xs_z(reversal)
        + float(p["w_trend"]) * _xs_z(trend)
        + float(p["w_avwap"]) * _xs_z(avwap_dev)
        + float(p["w_carry"]) * _xs_z(carry_proxy)
    )

    has_signal = (
        momentum.notna()
        | reversal.notna()
        | trend.notna()
        | avwap_dev.notna()
        | carry_proxy.notna()
    )
    eligible = active & has_signal & vol.notna()
    score = score.where(eligible)

    spy = signal_close["SPY"] if "SPY" in signal_close.columns else signal_close.iloc[:, 0]
    spy_ret = spy.pct_change(fill_method=None)
    market_trend = spy / spy.rolling(int(p["regime_window"]), min_periods=max(20, int(p["regime_window"]) // 2)).mean() - 1.0
    market_vol = spy_ret.rolling(int(p["vol_window"]), min_periods=max(10, int(p["vol_window"]) // 2)).std() * np.sqrt(252.0)
    risk_on = ((market_trend > 0.0) & (market_vol < float(p["regime_vol_cap"]))).astype(float)
    regime_scalar = (1.0 - float(p["regime_strength"])) + float(p["regime_strength"]) * risk_on
    regime_scalar = regime_scalar.clip(0.0, 1.0).fillna(0.0)

    top_n = int(np.clip(int(p["top_n"]), 1, len(close.columns)))
    rank = score.rank(axis=1, ascending=False, method="first")
    selected = (rank <= top_n) & (score > float(p["min_score"]))
    positive = score.where(selected, 0.0).clip(lower=0.0)
    inv_vol = (1.0 / vol.replace(0.0, np.nan)).replace([np.inf, -np.inf], np.nan).fillna(0.0)
    alpha = positive * inv_vol.where(selected, 0.0)
    gross_alpha = alpha.sum(axis=1)
    weights = alpha.div(gross_alpha.replace(0.0, np.nan), axis=0).fillna(0.0)

    expected_vol = (weights * vol.fillna(0.0)).sum(axis=1)
    leverage = (float(p["vol_target"]) / expected_vol.replace(0.0, np.nan)).clip(0.0, float(p["max_gross"])).fillna(0.0)
    weights = weights.mul(leverage * regime_scalar, axis=0)

    weights = weights * tradable
    cap = float(p["max_weight"])
    weights = weights.clip(lower=0.0, upper=cap)
    gross = weights.sum(axis=1)
    overflow = gross > float(p["max_gross"])
    if overflow.any():
        weights.loc[overflow] = weights.loc[overflow].div(gross.loc[overflow], axis=0) * float(p["max_gross"])

    span = max(1, int(p["smooth_span"]))
    if span > 1:
        weights = weights.ewm(span=span, adjust=False, min_periods=1).mean()
        weights = (weights * tradable).clip(lower=0.0, upper=cap)
        gross = weights.sum(axis=1)
        overflow = gross > float(p["max_gross"])
        if overflow.any():
            weights.loc[overflow] = weights.loc[overflow].div(gross.loc[overflow], axis=0) * float(p["max_gross"])

    warmup = max(int(p["mom_lookback"]), int(p["trend_window"]), int(p["carry_lookback"]), int(p["regime_window"])) + 2
    if len(weights) > warmup:
        weights.iloc[:warmup] = 0.0
    return weights.replace([np.inf, -np.inf], 0.0).fillna(0.0)
# EVOLVE-BLOCK-END


def get_params() -> dict:
    return dict(PARAMS)
'''


def render_strategy(params: dict, hypothesis: str) -> str:
    rendered = _TEMPLATE.replace("@HYPOTHESIS@", repr(hypothesis))
    rendered = rendered.replace("@PARAMS@", pprint.pformat(params, width=100, sort_dicts=True))
    rendered = rendered.replace("@STABILITY@", repr(STABILITY_KEYS))
    compile(rendered, "strategy_candidate.py", "exec")
    return rendered


def extract_block(source: str) -> str:
    start = source.index("# EVOLVE-BLOCK-START")
    end = source.index("# EVOLVE-BLOCK-END")
    return source[start:end]
