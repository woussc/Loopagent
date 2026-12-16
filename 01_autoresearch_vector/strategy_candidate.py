"""Mutable strategy candidate.

The autonomous loop may rewrite only the code between EVOLVE-BLOCK markers.
Everything outside the markers is stable adapter code used by the frozen
evaluator. Signals are end-of-day target weights; execution is deliberately
left to evaluator.py, which shifts them by one bar and fills at the next open.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

# EVOLVE-BLOCK-START
HYPOTHESIS = 'exploit best trial v1-trial-030: mutate max_weight 0.18125440023681755→0.12195914490154829, top_n 6→7, w_avwap 0.8700593072658516→0.8629050301381801'
PARAMS = {'carry_lookback': 141,
 'max_gross': 0.9703416771282753,
 'max_weight': 0.12195914490154829,
 'min_score': -0.05436261304708333,
 'mom_lookback': 86,
 'regime_strength': 0.65,
 'regime_vol_cap': 0.38602752226808057,
 'regime_window': 169,
 'rev_lookback': 4,
 'smooth_span': 5,
 'top_n': 7,
 'trend_window': 95,
 'vol_target': 0.12,
 'vol_window': 56,
 'w_avwap': 0.8629050301381801,
 'w_carry': 0.032760203269618864,
 'w_momentum': 0.3412918886175622,
 'w_reversal': 0.0,
 'w_trend': 0.11410834324455751}
STABILITY_PARAMS = ('mom_lookback', 'trend_window', 'vol_target', 'w_momentum', 'w_trend')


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
