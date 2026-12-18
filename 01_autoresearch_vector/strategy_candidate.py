"""Mutable strategy candidate.

The autonomous loop may rewrite only the code between EVOLVE-BLOCK markers.
Signals are sparse end-of-day target weights: NaN means no order, while finite
values are target percent weights for the next session.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

# EVOLVE-BLOCK-START
HYPOTHESIS = 'VUCA Edge Generator Iteration 2: multi-asset TSMOM with HYG/IEF credit dampener, defensive safe-haven rotation into positively trending GLD/IEF/TLT when breadth or credit stress leaves risk budget unused, and a causal 21d-vs-126d correlation-spike gross dampener.'
PARAMS = {'corr_excess_threshold': 0.15,
 'corr_floor': 0.65,
 'credit_floor': 0.65,
 'credit_window': 126,
 'crypto_max_weight': 0.08,
 'defensive_cap': 0.5,
 'max_weight': 0.2,
 'min_trend': 0.05,
 'mom_fast': 63,
 'mom_med': 126,
 'mom_slow': 252,
 'rebalance_interval': 21,
 'top_n': 8,
 'vol_shock_mult': 1.75,
 'vol_target': 0.1,
 'vol_window': 42}
STABILITY_PARAMS = ('mom_fast', 'mom_slow', 'vol_window', 'vol_target', 'rebalance_interval', 'defensive_cap', 'corr_floor')
STRUCTURE = 'vuca_tsmom_parity'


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
