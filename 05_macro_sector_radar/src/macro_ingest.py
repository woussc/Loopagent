"""Macro & Central Bank Pipeline ingestion and event-trigger breach detection."""
from __future__ import annotations

import io
import json
import os
import time
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

import pandas as pd
import requests

FRED_CSV_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}"
HEADERS = {
    "User-Agent": os.getenv(
        "HTTP_USER_AGENT",
        "Mozilla/5.0 (compatible; Google-Agent; +https://developers.google.com/crawling/docs/crawlers-fetchers/google-agent)",
    )
}


@dataclass
class MacroSnapshot:
    as_of_utc: str
    series: Dict[str, Dict[str, Optional[float | str]]]
    deltas: Dict[str, Optional[float]]
    breaches: List[str]
    trigger_fired: bool


def fetch_fred_series(series_id: str, timeout: int = 20, retries: int = 3) -> pd.Series:
    """Fetch a public FRED CSV series without requiring an API key, with backoff retry."""
    url = FRED_CSV_URL.format(series_id=series_id)
    last_err: Optional[Exception] = None
    for attempt in range(retries):
        try:
            resp = requests.get(url, headers=HEADERS, timeout=timeout)
            if resp.status_code in (403, 429, 500, 502, 503, 504):
                time.sleep(1.5 * (attempt + 1))
                resp.raise_for_status()
            resp.raise_for_status()
            df = pd.read_csv(io.StringIO(resp.text))
            if df.shape[1] < 2:
                raise ValueError(f"Unexpected FRED CSV format for {series_id}")
            date_col, val_col = df.columns[0], df.columns[1]
            df[date_col] = pd.to_datetime(df[date_col], errors="coerce")
            df[val_col] = pd.to_numeric(df[val_col], errors="coerce")
            df = df.dropna(subset=[date_col, val_col]).sort_values(date_col)
            if df.empty:
                raise ValueError(f"No valid observations returned for {series_id}")
            return df.set_index(date_col)[val_col]
        except Exception as exc:
            last_err = exc
            time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"Failed to fetch FRED series {series_id}: {last_err}")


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
    """Pull latest FRED prints, compute deltas vs prior snapshot (or 5-day lookback), and flag breaches."""
    raw_series: Dict[str, pd.Series] = {}
    latest_info: Dict[str, Dict[str, Optional[float | str]]] = {}
    deltas: Dict[str, Optional[float]] = {}
    breaches: List[str] = []

    for key, meta in macro_cfg.items():
        fred_id = meta["fred_id"]
        s = fetch_fred_series(fred_id)
        time.sleep(0.5)
        raw_series[key] = s
        latest_val = float(s.iloc[-1])
        latest_date = s.index[-1].strftime("%Y-%m-%d")

        ref_val: Optional[float] = None
        if prior_snapshot and key in prior_snapshot.get("series", {}):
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
