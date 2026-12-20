"""Macro & Central Bank Pipeline ingestion and event-trigger breach detection.

3-Tier Resilient Fetcher (handles GitHub Actions / Azure IP WAF blocks on fredgraph.csv):
  Tier 1: Official FRED JSON API (when FRED_API_KEY env var is set — zero WAF blocks).
  Tier 2: Public fredgraph.csv with realistic browser headers (or HTTP_USER_AGENT override).
  Tier 3: Automatic zero-key fallback (US Treasury.gov daily yield curve CSV for DGS10/DGS2;
          Yahoo Finance v8 JSON for JPY=X, DX-Y.NYB, and HYG proxy for HY_OAS).
"""
from __future__ import annotations

import io
import json
import os
import time
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pandas as pd
import requests

FRED_API_URL = "https://api.stlouisfed.org/fred/series/observations"
FRED_CSV_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}"
TREASURY_CSV_URL = (
    "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/"
    "daily-treasury-rates.csv/{year}/all?type=daily_treasury_yield_curve"
    "&field_tdr_date_value={year}&page&_format=csv"
)
YAHOO_CHART_URL = "https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?interval=1d&range=5y"

DEFAULT_BROWSER_UA = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)


def _headers() -> Dict[str, str]:
    ua = os.getenv("HTTP_USER_AGENT", DEFAULT_BROWSER_UA)
    return {
        "User-Agent": ua,
        "Accept": "text/csv,application/json,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
    }


@dataclass
class MacroSnapshot:
    as_of_utc: str
    series: Dict[str, Dict[str, Optional[float | str]]]
    deltas: Dict[str, Optional[float]]
    breaches: List[str]
    trigger_fired: bool


def _fetch_fred_api(series_id: str, api_key: str, timeout: int = 20) -> pd.Series:
    params = {
        "series_id": series_id,
        "api_key": api_key,
        "file_type": "json",
        "observation_start": "2018-01-01",
    }
    resp = requests.get(FRED_API_URL, params=params, headers=_headers(), timeout=timeout)
    resp.raise_for_status()
    obs = resp.json().get("observations", [])
    df = pd.DataFrame(obs)
    if df.empty or "date" not in df.columns or "value" not in df.columns:
        raise ValueError(f"Empty FRED API response for {series_id}")
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    df = df.dropna(subset=["date", "value"]).sort_values("date")
    return df.set_index("date")["value"]


def _fetch_fred_csv(series_id: str, timeout: int = 20) -> pd.Series:
    url = FRED_CSV_URL.format(series_id=series_id)
    resp = requests.get(url, headers=_headers(), timeout=timeout)
    resp.raise_for_status()
    df = pd.read_csv(io.StringIO(resp.text))
    if df.shape[1] < 2:
        raise ValueError(f"Unexpected FRED CSV format for {series_id}")
    date_col, val_col = df.columns[0], df.columns[1]
    df[date_col] = pd.to_datetime(df[date_col], errors="coerce")
    df[val_col] = pd.to_numeric(df[val_col], errors="coerce")
    df = df.dropna(subset=[date_col, val_col]).sort_values(date_col)
    if df.empty:
        raise ValueError(f"No valid observations in FRED CSV for {series_id}")
    return df.set_index(date_col)[val_col]


def _fetch_treasury_yield(col_name: str, years_back: int = 5, timeout: int = 20) -> pd.Series:
    """Fetch official daily US Treasury par yields from home.treasury.gov."""
    now_year = datetime.now(timezone.utc).year
    frames = []
    for yr in range(now_year - years_back, now_year + 1):
        url = TREASURY_CSV_URL.format(year=yr)
        try:
            resp = requests.get(url, headers=_headers(), timeout=timeout)
            if resp.status_code != 200 or "Date" not in resp.text[:80]:
                continue
            df = pd.read_csv(io.StringIO(resp.text))
            if "Date" in df.columns and col_name in df.columns:
                sub = df[["Date", col_name]].copy()
                sub["Date"] = pd.to_datetime(sub["Date"], errors="coerce")
                sub[col_name] = pd.to_numeric(sub[col_name], errors="coerce")
                frames.append(sub.dropna())
        except Exception:
            continue
    if not frames:
        raise ValueError(f"Treasury.gov returned no data for {col_name}")
    full = pd.concat(frames, ignore_index=True).drop_duplicates(subset=["Date"]).sort_values("Date")
    return full.set_index("Date")[col_name]


def _fetch_yahoo_daily(symbol: str, timeout: int = 20) -> pd.Series:
    url = YAHOO_CHART_URL.format(symbol=symbol)
    resp = requests.get(url, headers=_headers(), timeout=timeout)
    resp.raise_for_status()
    res = resp.json()["chart"]["result"][0]
    ts = res["timestamp"]
    closes = res["indicators"]["quote"][0]["close"]
    idx = pd.to_datetime(ts, unit="s", utc=True).tz_localize(None).normalize()
    s = pd.Series(closes, index=idx, dtype="float64").dropna()
    return s[~s.index.duplicated(keep="last")].sort_index()


def _fetch_fallback_series(series_id: str) -> Tuple[pd.Series, str]:
    if series_id == "DGS10":
        try:
            return _fetch_treasury_yield("10 Yr"), "TREASURY_GOV"
        except Exception:
            return _fetch_yahoo_daily("^TNX"), "YAHOO_^TNX"
    if series_id == "DGS2":
        return _fetch_treasury_yield("2 Yr"), "TREASURY_GOV"
    if series_id == "DEXJPUS":
        return _fetch_yahoo_daily("JPY=X"), "YAHOO_JPY=X"
    if series_id == "DTWEXBGS":
        return _fetch_yahoo_daily("DX-Y.NYB"), "YAHOO_DXY"
    if series_id == "BAMLH0A0HYM2":
        # Inverted HYG proxy (approximate credit-spread direction when FRED_API_KEY is unset)
        hyg = _fetch_yahoo_daily("HYG")
        # Convert HYG price moves to an inverted synthetic spread proxy (centered near 3.7%)
        proxy = 3.70 - ((hyg - hyg.iloc[-1]) / hyg.iloc[-1]) * 12.0
        return proxy.clip(lower=1.5), "YAHOO_HYG_PROXY"
    raise ValueError(f"No fallback configured for {series_id}")


def fetch_fred_series(series_id: str, timeout: int = 20) -> Tuple[pd.Series, str]:
    """Fetch macro series via 3-tier fallback: FRED API -> FRED CSV -> Treasury/Yahoo."""
    api_key = os.getenv("FRED_API_KEY", "").strip()
    if api_key:
        try:
            return _fetch_fred_api(series_id, api_key, timeout=timeout), "FRED_API"
        except Exception:
            pass

    if os.getenv("DISABLE_FRED_CSV", "").lower() != "true":
        for attempt in range(2):
            try:
                return _fetch_fred_csv(series_id, timeout=timeout), "FRED_CSV"
            except Exception:
                time.sleep(1.0 * (attempt + 1))

    return _fetch_fallback_series(series_id)


def load_prior_snapshot(path: Path) -> Optional[Dict]:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def build_macro_snapshot(
    macro_cfg: Dict,
    thresholds: Dict,
    prior_snapshot: Optional[Dict] = None,
) -> tuple[MacroSnapshot, Dict[str, pd.Series]]:
    """Pull latest macro prints, compute deltas vs prior snapshot (or 5-day lookback), and flag breaches."""
    raw_series: Dict[str, pd.Series] = {}
    latest_info: Dict[str, Dict[str, Optional[float | str]]] = {}
    deltas: Dict[str, Optional[float]] = {}
    breaches: List[str] = []

    for key, meta in macro_cfg.items():
        fred_id = meta["fred_id"]
        s, source_tag = fetch_fred_series(fred_id)
        time.sleep(0.25)
        raw_series[key] = s
        latest_val = float(s.iloc[-1])
        latest_date = s.index[-1].strftime("%Y-%m-%d")

        ref_val: Optional[float] = None
        if prior_snapshot and key in prior_snapshot.get("series", {}):
            if prior_snapshot["series"][key].get("source") == source_tag:
                ref_val = prior_snapshot["series"][key].get("value")
        if ref_val is None and len(s) >= 6:
            ref_val = float(s.iloc[-6])

        delta = None
        if ref_val is not None:
            if meta.get("unit") == "pct":
                delta = round((latest_val - ref_val) * 100.0, 1)
            else:
                delta = round(((latest_val / ref_val) - 1.0) * 100.0, 2)

        latest_info[key] = {
            "fred_id": fred_id,
            "source": source_tag,
            "date": latest_date,
            "value": round(latest_val, 4),
            "unit": meta.get("unit", ""),
        }
        deltas[key] = delta

    if "US10Y" in latest_info and "US2Y" in latest_info:
        spread_bps = round(
            (float(latest_info["US10Y"]["value"]) - float(latest_info["US2Y"]["value"])) * 100.0, 1
        )
        latest_info["SPREAD_2S10S"] = {
            "fred_id": "DGS10-DGS2",
            "source": latest_info["US10Y"]["source"],
            "date": latest_info["US10Y"]["date"],
            "value": spread_bps,
            "unit": "bps",
        }

    us10y_d = deltas.get("US10Y")
    if us10y_d is not None and abs(us10y_d) >= float(thresholds.get("us10y_bps_move", 15.0)):
        breaches.append(f"US10Y move {us10y_d:+.1f} bps (>= {thresholds['us10y_bps_move']} bps)")

    hy_d = deltas.get("HY_OAS")
    if hy_d is not None and abs(hy_d) >= float(thresholds.get("hy_oas_bps_move", 25.0)):
        breaches.append(f"US HY OAS move {hy_d:+.1f} bps (>= {thresholds['hy_oas_bps_move']} bps)")

    usdjpy_d = deltas.get("USDJPY")
    if usdjpy_d is not None and abs(usdjpy_d) >= float(thresholds.get("usdjpy_pct_move", 3.0)):
        breaches.append(f"USD/JPY move {usdjpy_d:+.2f}% (>= {thresholds['usdjpy_pct_move']}%)")

    snap = MacroSnapshot(
        as_of_utc=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        series=latest_info,
        deltas=deltas,
        breaches=breaches,
        trigger_fired=len(breaches) > 0,
    )
    return snap, raw_series


def save_macro_snapshot(snap: MacroSnapshot, out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(asdict(snap), indent=2), encoding="utf-8")
