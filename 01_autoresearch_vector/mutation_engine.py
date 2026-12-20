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


STRUCTURAL_ARCHETYPES = {
    "trend_canary": {
        "label": "cross-asset trend with IEF/cash canary filter",
        "params": {
            "mom_lookback": 126,
            "trend_window": 180,
            "vol_window": 63,
            "top_n": 5,
            "rebalance_interval": 21,
            "max_weight": 0.25,
            "defensive_weight": 0.40,
        },
        "int_ranges": {
            "mom_lookback": (63, 189),
            "trend_window": (120, 252),
            "vol_window": (42, 126),
            "top_n": (3, 8),
            "rebalance_interval": (15, 42),
        },
        "float_ranges": {"max_weight": (0.15, 0.35), "defensive_weight": (0.20, 0.60)},
        "stability": ("mom_lookback", "trend_window", "rebalance_interval", "max_weight"),
    },
    "monthly_parity": {
        "label": "low-turnover monthly inverse-volatility parity",
        "params": {
            "vol_window": 84,
            "top_n": 8,
            "rebalance_interval": 21,
            "vol_target": 0.10,
            "max_weight": 0.20,
        },
        "int_ranges": {"vol_window": (42, 126), "top_n": (5, 12), "rebalance_interval": (15, 35)},
        "float_ranges": {"vol_target": (0.06, 0.16), "max_weight": (0.10, 0.30)},
        "stability": ("vol_window", "rebalance_interval", "vol_target", "max_weight"),
    },
    "macro_regime_parity": {
        # Base weights are identical to monthly_parity at the trial-63
        # incumbent params; vol_target stays fixed at 0.11 in the template
        # (p.get default, not a mutated param) so the five mutated params
        # below are the only degrees of freedom.  HY_OAS is NaN before
        # 2023-12 in the radar CSV (FRED ICE restriction), so the credit
        # dampener is inert -- risk_scale == 1 -- until enough HY history
        # accrues; in-sample this archetype therefore equals monthly_parity.
        "label": "monthly inverse-vol parity with HY OAS credit-stress dampener",
        "params": {
            "vol_window": 63,
            "top_n": 7,
            "rebalance_interval": 25,
            "max_weight": 0.18,
            "credit_dampener_floor": 0.55,
        },
        "int_ranges": {"vol_window": (42, 105), "top_n": (5, 10), "rebalance_interval": (15, 35)},
        "float_ranges": {"max_weight": (0.12, 0.25), "credit_dampener_floor": (0.35, 0.85)},
        "stability": ("vol_window", "rebalance_interval", "max_weight", "credit_dampener_floor"),
    },
    "defensive_parity": {
        "label": "vol-targeted defensive parity",
        "params": {
            "vol_window": 84,
            "rebalance_interval": 21,
            "vol_target": 0.08,
            "max_weight": 0.30,
        },
        "int_ranges": {"vol_window": (42, 126), "rebalance_interval": (15, 35)},
        "float_ranges": {"vol_target": (0.05, 0.14), "max_weight": (0.20, 0.45)},
        "stability": ("vol_window", "rebalance_interval", "vol_target", "max_weight"),
    },
    "vuca_tsmom_parity": {
        "label": "VUCA Edge Generator v2: multi-asset TSMOM, credit dampener, safe-haven rotation, correlation-spike dampener",
        "params": {
            "mom_fast": 63,
            "mom_med": 126,
            "mom_slow": 252,
            "vol_window": 42,
            "credit_window": 126,
            "credit_floor": 0.65,
            "vol_shock_mult": 1.75,
            "top_n": 8,
            "min_trend": 0.05,
            "rebalance_interval": 21,
            "vol_target": 0.10,
            "max_weight": 0.20,
            "crypto_max_weight": 0.08,
            "defensive_cap": 0.50,
            "corr_excess_threshold": 0.15,
            "corr_floor": 0.65,
        },
        "int_ranges": {
            "mom_fast": (42, 84),
            "mom_med": (84, 168),
            "mom_slow": (189, 252),
            "vol_window": (21, 63),
            "credit_window": (63, 189),
            "top_n": (5, 12),
            "rebalance_interval": (15, 30),
        },
        "float_ranges": {
            "credit_floor": (0.50, 0.85),
            "vol_shock_mult": (1.50, 2.25),
            "min_trend": (0.02, 0.12),
            "vol_target": (0.07, 0.14),
            "max_weight": (0.15, 0.28),
            "crypto_max_weight": (0.03, 0.08),
            "defensive_cap": (0.25, 0.65),
            "corr_excess_threshold": (0.08, 0.25),
            "corr_floor": (0.50, 0.85),
        },
        "stability": (
            "mom_fast",
            "mom_slow",
            "vol_window",
            "vol_target",
            "rebalance_interval",
            "defensive_cap",
            "corr_floor",
        ),
    },
}


def mutate_structural_params(base: dict, structure: str, rng: np.random.Generator, n_mutations: int = 2) -> dict:
    spec = STRUCTURAL_ARCHETYPES[structure]
    p = copy.deepcopy(base)
    keys = list(spec["int_ranges"]) + list(spec["float_ranges"])
    chosen = rng.choice(keys, size=min(n_mutations, len(keys)), replace=False)
    for key in chosen:
        if key in spec["int_ranges"]:
            lo, hi = spec["int_ranges"][key]
            factor = float(np.exp(rng.normal(0.0, 0.18)))
            p[key] = int(np.clip(round(int(p.get(key, spec["params"][key])) * factor), lo, hi))
        else:
            lo, hi = spec["float_ranges"][key]
            delta = float(rng.normal(0.0, 0.15 * (hi - lo)))
            p[key] = float(np.clip(float(p.get(key, spec["params"][key])) + delta, lo, hi))
    return p


def _structural_row_round(row: dict) -> str:
    if row.get("round"):
        return str(row["round"])
    return str(row.get("experiment_id", "")).split("-trial-", 1)[0]


def propose_structural_candidate(trial_index: int, prior_rows: list[dict] | None = None, seed: int = 0) -> dict:
    """Programmatic OpenEvolve-style proposal over low-degree structural templates."""
    rng = np.random.default_rng(seed + trial_index * 1009)
    prior_rows = prior_rows or []
    structural_rows = [r for r in prior_rows if r.get("structure") in STRUCTURAL_ARCHETYPES]
    invalidated_rounds = {
        str(r.get("round"))
        for r in prior_rows
        if r.get("event") == "round_status" and r.get("status") == "invalidated_methodology_bug"
    }
    active_rows = [r for r in structural_rows if _structural_row_round(r) not in invalidated_rounds]
    active_kept = [
        r
        for r in active_rows
        if r.get("keep_or_discard") == "keep" and isinstance(r.get("params"), dict) and r.get("structure") in STRUCTURAL_ARCHETYPES
    ]

    template_names = list(STRUCTURAL_ARCHETYPES)
    explored_structures = {str(r.get("structure")) for r in active_rows}
    if len(explored_structures) < len(template_names):
        structure = next(name for name in template_names if name not in explored_structures)
        params = mutate_structural_params(STRUCTURAL_ARCHETYPES[structure]["params"], structure, rng, n_mutations=2)
        hypothesis = f"explore structural template: {STRUCTURAL_ARCHETYPES[structure]['label']}"
    elif active_kept and float(rng.random()) < 0.75:
        best = max(active_kept, key=lambda r: float(r.get("Val_Sharpe", -999.0)))
        structure = str(best["structure"])
        params = mutate_structural_params(best["params"], structure, rng, n_mutations=2)
        hypothesis = f"exploit structural {structure} from {best.get('experiment_id')}: low-DOF neighborhood mutation"
    else:
        structure = template_names[int(rng.integers(0, len(template_names)))]
        params = mutate_structural_params(STRUCTURAL_ARCHETYPES[structure]["params"], structure, rng, n_mutations=2)
        hypothesis = f"explore structural template: {STRUCTURAL_ARCHETYPES[structure]['label']}"

    return {
        "params": params,
        "hypothesis": hypothesis,
        "structure": structure,
        "source": render_structural_strategy(params, hypothesis, structure),
    }


_STRUCTURAL_TEMPLATE = '''"""Mutable strategy candidate.

The autonomous loop may rewrite only the code between EVOLVE-BLOCK markers.
Signals are sparse end-of-day target weights: NaN means no order, while finite
values are target percent weights for the next session.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

# EVOLVE-BLOCK-START
HYPOTHESIS = @HYPOTHESIS@
PARAMS = @PARAMS@
STABILITY_PARAMS = @STABILITY@
STRUCTURE = @STRUCTURE@


def _zscore(frame: pd.DataFrame) -> pd.DataFrame:
    mean = frame.mean(axis=1)
    std = frame.std(axis=1).replace(0.0, np.nan)
    return frame.sub(mean, axis=0).div(std, axis=0).clip(-2.5, 2.5)


def _normalize(alpha: pd.DataFrame, cap: float) -> pd.DataFrame:
    gross = alpha.sum(axis=1)
    weights = alpha.div(gross.replace(0.0, np.nan), axis=0).fillna(0.0)
    return weights.clip(lower=0.0, upper=cap)


def _sparse_monthly(weights: pd.DataFrame, interval: int, warmup: int, events: pd.Series | None = None) -> pd.DataFrame:
    if not len(weights):
        return weights
    interval = max(5, int(interval))
    warmup = int(np.clip(warmup, 0, len(weights) - 1))
    update = np.zeros(len(weights), dtype=bool)
    update[warmup::interval] = True
    update[warmup] = True
    if events is not None:
        event_update = events.reindex(weights.index).fillna(False).astype(bool).to_numpy(copy=True)
        event_update[:warmup] = False
        update |= event_update
    mask = pd.DataFrame(np.repeat(update[:, None], len(weights.columns), axis=1), index=weights.index, columns=weights.columns)
    return weights.where(mask)


def generate_signals(data: dict[str, pd.DataFrame], params: dict | None = None) -> pd.DataFrame:
    """Return causal sparse target weights for one low-degree structural template."""
    p = dict(PARAMS)
    if params:
        p.update(params)

    close = data["close"].astype(float)
    tradable = data.get("tradable", pd.DataFrame(1.0, index=close.index, columns=close.columns)).astype(float)
    active = tradable.astype(bool)
    signal_close = close.where(active)
    returns = signal_close.pct_change(fill_method=None)
    vol_window = int(p["vol_window"])
    vol = returns.rolling(vol_window, min_periods=max(20, vol_window // 2)).std() * np.sqrt(252.0)
    inv_vol = (1.0 / vol.replace(0.0, np.nan)).replace([np.inf, -np.inf], np.nan)
    eligible = active & vol.notna()
    rebalance_interval = int(p["rebalance_interval"])
    allocation_events = None

    if STRUCTURE == "trend_canary":
        mom_lookback = int(p["mom_lookback"])
        trend_window = int(p["trend_window"])
        momentum = signal_close / signal_close.shift(mom_lookback) - 1.0
        trend = signal_close / signal_close.rolling(trend_window, min_periods=max(40, trend_window // 2)).mean() - 1.0
        score = 0.70 * _zscore(momentum) + 0.30 * _zscore(trend)
        eligible_momentum = eligible & momentum.notna() & trend.notna()
        rank = score.where(eligible_momentum).rank(axis=1, ascending=False, method="first")
        selected = (rank <= int(p["top_n"])) & (momentum > 0.0)
        alpha = inv_vol.where(selected & eligible_momentum, 0.0).fillna(0.0)
        risk_weights = _normalize(alpha, float(p["max_weight"]))

        spy = signal_close["SPY"] if "SPY" in signal_close.columns else signal_close.iloc[:, 0]
        spy_trend = spy / spy.rolling(trend_window, min_periods=max(40, trend_window // 2)).mean() - 1.0
        risk_on = (spy_trend > 0.0).fillna(False).astype(float)
        weights = risk_weights.mul(risk_on, axis=0)
        allocation_state = pd.Series(0, index=close.index, dtype=int)
        allocation_state.loc[risk_on == 1.0] = 1

        if "IEF" in weights.columns:
            ief = signal_close["IEF"]
            ief_momentum = ief / ief.shift(max(42, mom_lookback // 2)) - 1.0
            use_defensive = (risk_on == 0.0) & (ief_momentum > 0.0)
            weights.loc[use_defensive.fillna(False), :] = 0.0
            weights.loc[use_defensive.fillna(False), "IEF"] = float(p["defensive_weight"])
            allocation_state.loc[use_defensive.fillna(False)] = 2
        allocation_events = allocation_state.ne(allocation_state.shift()).fillna(False)
        warmup = max(mom_lookback, trend_window, vol_window) + 2

    elif STRUCTURE == "monthly_parity":
        rank = inv_vol.where(eligible).rank(axis=1, ascending=False, method="first")
        selected = rank <= int(p["top_n"])
        alpha = inv_vol.where(selected, 0.0).fillna(0.0)
        weights = _normalize(alpha, float(p["max_weight"]))
        expected_vol = (weights * vol.fillna(0.0)).sum(axis=1)
        leverage = (float(p["vol_target"]) / expected_vol.replace(0.0, np.nan)).clip(0.0, 1.0).fillna(0.0)
        weights = weights.mul(leverage, axis=0)
        warmup = vol_window + 2

    elif STRUCTURE == "macro_regime_parity":
        # Base weights identical to monthly_parity.  vol_target is fixed at
        # the trial-63 incumbent 0.11 via p.get default and is NOT mutated;
        # the five mutated params are vol_window, top_n, rebalance_interval,
        # max_weight and credit_dampener_floor.
        rank = inv_vol.where(eligible).rank(axis=1, ascending=False, method="first")
        selected = rank <= int(p["top_n"])
        alpha = inv_vol.where(selected, 0.0).fillna(0.0)
        weights = _normalize(alpha, float(p["max_weight"]))
        expected_vol = (weights * vol.fillna(0.0)).sum(axis=1)
        leverage = (float(p.get("vol_target", 0.11)) / expected_vol.replace(0.0, np.nan)).clip(0.0, 1.0).fillna(0.0)
        weights = weights.mul(leverage, axis=0)

        # Credit-stress dampener from lagged macro factors (data["macro"] is
        # already shifted one session by the loader; rolling stats here use
        # only rows up to each date, so risk_scale is causal per date and
        # _sparse_monthly then samples it at rebalance rows only).
        # HY_OAS is NaN before 2023-12 in the radar CSV (FRED ICE
        # restriction): hy_z is NaN there, risk_scale stays 1.0, and this
        # branch reproduces monthly_parity exactly until HY history accrues.
        floor = float(p.get("credit_dampener_floor", 0.55))
        risk_scale = pd.Series(1.0, index=close.index)
        macro = data.get("macro")
        if macro is not None and "HY_OAS" in getattr(macro, "columns", []):
            hy = pd.to_numeric(macro["HY_OAS"].reindex(close.index), errors="coerce")
            hy_mean = hy.rolling(126, min_periods=63).mean()
            hy_std = hy.rolling(126, min_periods=63).std().clip(lower=0.10)
            hy_z = (hy - hy_mean) / hy_std
            # 1.0 at hy_z <= 0.75, linear down to floor at hy_z == 2.0.
            risk_scale = (
                1.0 - (hy_z - 0.75).clip(lower=0.0) / 1.25 * (1.0 - floor)
            ).clip(lower=floor, upper=1.0)
            risk_scale = risk_scale.where(hy_z.notna(), 1.0)
            if "SPREAD_2S10S_BPS" in macro.columns:
                spread = pd.to_numeric(
                    macro["SPREAD_2S10S_BPS"].reindex(close.index), errors="coerce"
                )
                inverted = ((spread < 0.0) & (hy_z > 0.25)).fillna(False)
                risk_scale = risk_scale.where(
                    ~inverted, (risk_scale * 0.90).clip(lower=floor)
                )
            risk_scale = risk_scale.fillna(1.0).clip(lower=floor, upper=1.0)

        defensive_names = [x for x in ("IEF", "TLT", "GLD") if x in close.columns]
        nondef_names = [c for c in close.columns if c not in defensive_names]
        base_nondef = weights[nondef_names].sum(axis=1)
        weights.loc[:, nondef_names] = weights[nondef_names].mul(risk_scale, axis=0)
        freed = (1.0 - risk_scale) * base_nondef

        # Rotate half the freed weight into IEF/GLD, split evenly and
        # respecting the max_weight cap and tradability of each receiver;
        # the other half stays in cash.  Gross therefore never exceeds the
        # base gross (<= 1); the shared renormalize guard below still runs.
        receivers = [x for x in ("IEF", "GLD") if x in close.columns]
        if receivers:
            headroom = pd.DataFrame(
                {
                    c: (float(p["max_weight"]) - weights[c])
                    .clip(lower=0.0)
                    .where(active[c], 0.0)
                    for c in receivers
                },
                index=close.index,
            )
            alloc_total = np.minimum(freed * 0.5, headroom.sum(axis=1)).clip(lower=0.0)
            add = pd.DataFrame(0.0, index=close.index, columns=receivers)
            remaining = alloc_total.copy()
            for i, c in enumerate(receivers):
                fair = remaining / (len(receivers) - i)
                add[c] = np.minimum(fair, headroom[c]).clip(lower=0.0)
                remaining = (remaining - add[c]).clip(lower=0.0)
            for c in receivers:
                extra = np.minimum(remaining, (headroom[c] - add[c]).clip(lower=0.0))
                add[c] = add[c] + extra
                remaining = (remaining - extra).clip(lower=0.0)
            for c in receivers:
                weights[c] = weights[c] + add[c]
        warmup = vol_window + 2

    elif STRUCTURE == "defensive_parity":
        defensive_names = [x for x in ("IEF", "TLT", "LQD", "GLD") if x in close.columns]
        defensive_inv_vol = inv_vol.where(eligible)[defensive_names]
        rank = defensive_inv_vol.rank(axis=1, ascending=False, method="first")
        selected = rank <= min(4, len(defensive_names))
        alpha = defensive_inv_vol.where(selected, 0.0).fillna(0.0)
        defensive_weights = _normalize(alpha, float(p["max_weight"]))
        weights = pd.DataFrame(0.0, index=close.index, columns=close.columns)
        weights.loc[:, defensive_names] = defensive_weights
        expected_vol = (weights * vol.fillna(0.0)).sum(axis=1)
        leverage = (float(p["vol_target"]) / expected_vol.replace(0.0, np.nan)).clip(0.0, 1.0).fillna(0.0)
        weights = weights.mul(leverage, axis=0)
        warmup = vol_window + 2

    elif STRUCTURE == "vuca_tsmom_parity":
        fast = int(p["mom_fast"])
        med = int(p["mom_med"])
        slow = int(p["mom_slow"])
        r_fast = signal_close / signal_close.shift(fast) - 1.0
        r_med = signal_close / signal_close.shift(med) - 1.0
        r_slow = signal_close / signal_close.shift(slow) - 1.0
        vol_safe = vol.replace(0.0, np.nan)

        t_sign = ((r_fast > 0).astype(float) + (r_med > 0).astype(float) + (r_slow > 0).astype(float)) / 3.0
        raw_sharpe = (
            (r_fast / (vol_safe * np.sqrt(fast / 252.0)))
            + (r_med / (vol_safe * np.sqrt(med / 252.0)))
            + (r_slow / (vol_safe * np.sqrt(slow / 252.0)))
        ) / 3.0
        trend_strength = (t_sign * np.tanh(raw_sharpe.clip(lower=0.0))).where(eligible, 0.0)

        if "HYG" in signal_close.columns and "IEF" in signal_close.columns:
            credit = signal_close["HYG"] / signal_close["IEF"].replace(0.0, np.nan)
            credit_z = credit / credit.rolling(int(p["credit_window"]), min_periods=30).mean() - 1.0
            credit_scalar = (1.0 + credit_z.clip(upper=0.0) * 5.0).clip(float(p["credit_floor"]), 1.0).fillna(1.0)
        else:
            credit_scalar = pd.Series(1.0, index=close.index)

        spy = signal_close["SPY"] if "SPY" in signal_close.columns else signal_close.iloc[:, 0]
        spy_r = spy.pct_change(fill_method=None)
        spy_v10 = spy_r.rolling(10, min_periods=5).std() * np.sqrt(252.0)
        spy_v63 = spy_r.rolling(63, min_periods=20).std() * np.sqrt(252.0)
        vol_shock = (spy_v10 > float(p["vol_shock_mult"]) * spy_v63.replace(0.0, np.nan)) & (spy_v10 > 0.25)

        top_n = int(p["top_n"])
        max_w = float(p["max_weight"])
        crypto_cap = min(float(p["crypto_max_weight"]), 0.08)
        vol_target = float(p["vol_target"])
        min_trend = float(p["min_trend"])
        defensive_cap = float(p.get("defensive_cap", 0.50))
        corr_excess_threshold = float(p.get("corr_excess_threshold", 0.15))
        corr_floor = float(p.get("corr_floor", 0.65))
        crypto_mask = np.array(["-USD" in str(c) for c in close.columns])
        # Edge Generator Iteration 2: GLD/IEF/TLT form a separate safe-haven
        # sleeve. They no longer compete for risk budget; they only receive
        # unused budget under the rotation trigger below.
        defensive_names = [x for x in ("GLD", "IEF", "TLT") if x in close.columns]
        defensive_mask = np.array([str(c) in defensive_names for c in close.columns])
        etf_mask = ~crypto_mask
        warmup = max(slow, int(p["credit_window"]), 63) + 2

        sparse = pd.DataFrame(np.nan, index=close.index, columns=close.columns)
        inv_vol_clean = inv_vol.fillna(0.0)
        last_rebal = -999
        for i in range(len(close)):
            if i == 0:
                sparse.iloc[i] = 0.0
                continue
            if i < warmup:
                continue
            shock_now = bool(vol_shock.iloc[i]) if pd.notna(vol_shock.iloc[i]) else False
            if (i - last_rebal) < rebalance_interval and not (shock_now and (i - last_rebal) >= 5):
                continue
            last_rebal = i

            ts_row = trend_strength.iloc[i]
            risk_ts = ts_row[~defensive_mask]
            n_risk_pass = int((risk_ts > min_trend).sum())
            pos = risk_ts[risk_ts > min_trend].sort_values(ascending=False)
            if top_n < len(close.columns):
                pos = pos.iloc[:top_n]
            row_w = np.zeros(len(close.columns), dtype=float)
            if len(pos) > 0:
                iv = inv_vol_clean.iloc[i][pos.index]
                raw = pos * iv
                if raw.sum() > 0:
                    w_sub = raw / raw.sum()
                    for col, val in w_sub.items():
                        row_w[close.columns.get_loc(col)] = float(val)

            credit_now = float(credit_scalar.iloc[i])
            if row_w.sum() > 0 and i >= 63:
                sub_rets = returns.iloc[i - 63 : i].fillna(0.0).to_numpy()
                port_hist = sub_rets @ row_w
                p_vol_63 = float(np.std(port_hist, ddof=1) * np.sqrt(252.0))
                p_vol_10 = float(np.std(port_hist[-10:], ddof=1) * np.sqrt(252.0))
                p_vol = max(p_vol_63, p_vol_10 if shock_now else 0.0)
                if p_vol > 1e-4:
                    lev = min(1.0, vol_target / p_vol)
                    row_w = row_w * lev * credit_now

            # (a) Defensive safe-haven rotation: when breadth collapses
            # (<3 risk assets pass) or credit stress bites, rotate unused
            # risk budget (capped at defensive_cap) into GLD/IEF/TLT only
            # where each safe haven's own trend is positive. If safe havens
            # also trend down, the remainder stays in cash.
            if defensive_names and (n_risk_pass < 3 or credit_now < 0.85):
                unused = min(defensive_cap, max(0.0, 1.0 - float(row_w.sum())))
                if unused > 0.0:
                    d_ts = ts_row[defensive_names]
                    d_ts = d_ts[(d_ts > 0.0) & (tradable.iloc[i][d_ts.index] > 0.0)]
                    if len(d_ts) > 0:
                        raw_d = d_ts * inv_vol_clean.iloc[i][d_ts.index]
                        if raw_d.sum() > 0:
                            alloc = unused * raw_d / raw_d.sum()
                            for col, val in alloc.items():
                                row_w[close.columns.get_loc(col)] += float(val)

            # (b) Causal correlation-spike dampener: 21-day average pairwise
            # correlation of the active ETF universe vs its 126-day baseline
            # (both windows end at i; no future rows). Excess correlation
            # above the threshold scales gross exposure down smoothly,
            # floored at corr_floor.
            if i >= 126 and row_w.sum() > 0:
                tradable_window = tradable.iloc[i - 125 : i + 1].to_numpy(dtype=float)
                active_etf = etf_mask & (tradable_window.min(axis=0) > 0.0)
                if int(active_etf.sum()) >= 3:
                    rets = returns.iloc[i - 125 : i + 1].to_numpy(dtype=float)[:, active_etf]
                    rets = np.where(np.isfinite(rets), rets, 0.0)

                    def _avg_pairwise_corr(mat: np.ndarray) -> float:
                        if mat.shape[0] < 3 or mat.shape[1] < 2:
                            return float("nan")
                        corr = np.corrcoef(mat, rowvar=False)
                        iu = np.triu_indices(corr.shape[0], k=1)
                        vals = corr[iu]
                        vals = vals[np.isfinite(vals)]
                        return float(vals.mean()) if len(vals) else float("nan")

                    corr_fast = _avg_pairwise_corr(rets[-21:])
                    corr_base = _avg_pairwise_corr(rets)
                    if np.isfinite(corr_fast) and np.isfinite(corr_base):
                        excess = corr_fast - corr_base
                        if excess > corr_excess_threshold:
                            scalar = max(corr_floor, 1.0 - (excess - corr_excess_threshold))
                            row_w = row_w * min(1.0, scalar)

            caps = np.where(crypto_mask, crypto_cap, np.where(defensive_mask, defensive_cap, max_w))
            row_w = np.clip(row_w, 0.0, caps) * tradable.iloc[i].to_numpy(dtype=float)
            gross = float(np.sum(row_w))
            if gross > 1.0:
                row_w = row_w / gross
            sparse.iloc[i] = row_w
        return sparse.clip(lower=0.0, upper=1.0)

    else:
        raise ValueError(f"unknown structural template {STRUCTURE}")

    weights = weights * tradable
    gross = weights.sum(axis=1)
    overflow = gross > 1.0
    if overflow.any():
        weights.loc[overflow] = weights.loc[overflow].div(gross.loc[overflow], axis=0)
    sparse = _sparse_monthly(weights.replace([np.inf, -np.inf], np.nan), rebalance_interval, warmup, allocation_events)
    return sparse.clip(lower=0.0, upper=1.0)
# EVOLVE-BLOCK-END


def get_params() -> dict:
    return dict(PARAMS)
'''


def render_structural_strategy(params: dict, hypothesis: str, structure: str) -> str:
    if structure not in STRUCTURAL_ARCHETYPES:
        raise ValueError(f"unknown structural template {structure}")
    rendered = _STRUCTURAL_TEMPLATE.replace("@HYPOTHESIS@", repr(hypothesis))
    rendered = rendered.replace("@PARAMS@", pprint.pformat(params, width=100, sort_dicts=True))
    rendered = rendered.replace("@STABILITY@", repr(STRUCTURAL_ARCHETYPES[structure]["stability"]))
    rendered = rendered.replace("@STRUCTURE@", repr(structure))
    compile(rendered, "strategy_candidate.py", "exec")
    return rendered
