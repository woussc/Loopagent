"""Contemporaneous-only 36-month rolling OLS macro stress-testing engine.

Design boundary (Decision 5):
- Strictly contemporaneous monthly regressions: r_t = a + b1*dUS10Y_t + b2*dHYOAS_t + b3*dUSD_t + e_t
- Zero 1-month lagged forecasting (proven coin-flip in Test 1).
"""
from __future__ import annotations

import os
import time
from typing import Dict, List, Optional

import pandas as pd
import requests
import statsmodels.api as sm

YAHOO_CHART_URL = "https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?interval=1mo&range=5y"
DEFAULT_BROWSER_UA = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)


def _headers() -> Dict[str, str]:
    return {"User-Agent": os.getenv("HTTP_USER_AGENT", DEFAULT_BROWSER_UA)}


def fetch_monthly_returns(ticker: str, timeout: int = 20) -> Optional[pd.Series]:
    """Fetch 5-year monthly adjusted returns (%) via yfinance (primary) with Yahoo v8 JSON fallback."""
    # Primary: yfinance (handles crumb/cookies reliably on GitHub Actions)
    try:
        import yfinance as yf
        hist = yf.Ticker(ticker.upper()).history(period="5y", interval="1mo", auto_adjust=True)
        if hist is not None and not hist.empty and "Close" in hist.columns:
            s = hist["Close"].dropna()
            idx = pd.to_datetime(s.index)
            if idx.tz is not None:
                idx = idx.tz_convert(None)
            s.index = idx
            s = s.resample("ME").last().pct_change() * 100.0
            if len(s.dropna()) >= 18:
                return s.dropna()
    except Exception:
        pass

    # Fallback: Yahoo v8 JSON
    url = YAHOO_CHART_URL.format(symbol=ticker.upper())
    try:
        resp = requests.get(url, headers=_headers(), timeout=timeout)
        resp.raise_for_status()
        res = resp.json()["chart"]["result"][0]
        timestamps = res["timestamp"]
        adj = (
            res.get("indicators", {}).get("adjclose", [{}])[0].get("adjclose")
            or res.get("indicators", {}).get("quote", [{}])[0].get("close")
        )
        if not timestamps or not adj:
            return None
        idx = pd.to_datetime(timestamps, unit="s", utc=True).tz_localize(None)
        s = pd.Series(adj, index=idx, dtype="float64").dropna()
        s = s.resample("ME").last().pct_change() * 100.0
        return s.dropna()
    except Exception:
        return None


def run_contemporaneous_stress(
    tickers: List[str],
    raw_macro: Dict[str, pd.Series],
    stress_shocks: Dict[str, Dict],
    window_months: int = 36,
) -> pd.DataFrame:
    """Estimate contemporaneous 36m OLS factor betas and project scenario impacts."""
    m_10y = raw_macro["US10Y"].resample("ME").last().diff() * 100.0            # bps
    m_hy = raw_macro["HY_OAS"].resample("ME").last().diff() * 100.0           # bps
    m_usd = raw_macro["DXY_BROAD"].resample("ME").last().pct_change() * 100.0 # pct

    factors = pd.DataFrame({
        "d_us10y_bps": m_10y,
        "d_hy_oas_bps": m_hy,
        "d_usd_pct": m_usd,
    }).dropna()

    rows = []
    for t in tickers:
        ret = fetch_monthly_returns(t)
        time.sleep(0.2)
        if ret is None or ret.empty:
            rows.append({"ticker": t, "status": "MISSING_PRICE"})
            continue

        df = pd.concat([ret.rename("ret"), factors], axis=1).dropna().tail(window_months)
        if len(df) < 18:
            rows.append({"ticker": t, "n_obs": len(df), "status": "INSUFFICIENT_HISTORY"})
            continue

        X = sm.add_constant(df[["d_us10y_bps", "d_hy_oas_bps", "d_usd_pct"]])
        model = sm.OLS(df["ret"], X).fit()

        b_10y = float(model.params["d_us10y_bps"])
        b_hy = float(model.params["d_hy_oas_bps"])
        b_usd = float(model.params["d_usd_pct"])

        row = {
            "ticker": t,
            "n_obs": int(len(df)),
            "r2": round(float(model.rsquared), 3),
            "beta_us10y_per_100bps": round(b_10y * 100.0, 2),
            "beta_hy_per_100bps": round(b_hy * 100.0, 2),
            "beta_usd_per_1pct": round(b_usd, 2),
            "status": "OK",
        }
        for shock_name, cfg in stress_shocks.items():
            impact = (
                b_10y * float(cfg["d_us10y_bps"])
                + b_hy * float(cfg["d_hy_oas_bps"])
                + b_usd * float(cfg["d_usd_pct"])
            )
            row[f"shock_{shock_name}_pct"] = round(impact, 2)
        rows.append(row)

    return pd.DataFrame(rows)
