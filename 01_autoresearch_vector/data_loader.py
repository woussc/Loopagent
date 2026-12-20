"""Clean cached OHLCV data for the autoresearch vector universe.

Downloads are cached as one parquet file per symbol.  The aligned panel is
restricted to sessions in which the ETF tape is open, so crypto weekend prints
cannot create impossible ETF fills; weekend crypto moves are captured in the
next trading session's open-to-close return.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd
import yfinance as yf

ETF_TICKERS = [
    "SPY",
    "QQQ",
    "IWM",
    "DIA",
    "EFA",
    "EEM",
    "TLT",
    "IEF",
    "LQD",
    "HYG",
    "GLD",
    "SLV",
    "XLF",
    "XLE",
    "XLK",
]
CRYPTO_TICKERS = ["BTC-USD", "ETH-USD", "SOL-USD", "XRP-USD", "DOGE-USD"]
UNIVERSE = ETF_TICKERS + CRYPTO_TICKERS

CACHE_START = "2014-12-15"
CACHE_END = "2026-12-02"
FIELDS = ("open", "high", "low", "close", "volume")

ROOT = Path(__file__).resolve().parent
DEFAULT_CACHE_DIR = ROOT / "data_cache"
QUALITY_PATH = ROOT / "results" / "data_quality.json"

# Macro bridge: daily factors published by 05_macro_sector_radar.  The panel
# handed to candidates carries these lagged one session (see load_macro_panel),
# so a signal dated t can only use macro prints dated before t.
MACRO_COLUMNS = ["US10Y", "US2Y", "HY_OAS", "SPREAD_2S10S_BPS", "DXY_BROAD"]
MACRO_PATH = ROOT.parent / "05_macro_sector_radar" / "data" / "macro_factors.csv"


def _cache_name(ticker: str) -> str:
    return ticker.replace("-", "_").replace("=", "_") + "_ohlcv_v2.parquet"


def _flatten_yfinance_frame(frame: pd.DataFrame, ticker: str) -> pd.DataFrame:
    if frame.empty:
        raise ValueError(f"no rows returned for {ticker}")
    out = frame.copy()
    if isinstance(out.columns, pd.MultiIndex):
        # yfinance has used both (field, ticker) and (ticker, field) layouts.
        if ticker in out.columns.get_level_values(0):
            out = out.xs(ticker, axis=1, level=0, drop_level=True)
        elif ticker in out.columns.get_level_values(1):
            out = out.xs(ticker, axis=1, level=1, drop_level=True)
        else:
            out.columns = [str(c[0]).lower() for c in out.columns]
    out.columns = [str(c).lower().replace(" ", "_") for c in out.columns]
    required = ["open", "high", "low", "close", "volume"]
    missing = [c for c in required if c not in out.columns]
    if missing:
        raise ValueError(f"{ticker}: missing fields {missing}; columns={list(out.columns)}")
    out = out[required].copy()
    out.index = pd.to_datetime(out.index).tz_localize(None)
    out.index.name = "date"
    return out.sort_index()


def clean_ohlcv(frame: pd.DataFrame, ticker: str) -> tuple[pd.DataFrame, dict]:
    """Remove impossible prints and extreme bad ticks without inventing data."""
    x = frame.copy()
    for col in FIELDS:
        x[col] = pd.to_numeric(x[col], errors="coerce")

    rows_in = int(len(x))
    impossible = (
        (x["open"] <= 0)
        | (x["high"] <= 0)
        | (x["low"] <= 0)
        | (x["close"] <= 0)
        | (x["high"] < x["low"])
        | (x["open"] > x["high"] * 1.000001)
        | (x["open"] < x["low"] * 0.999999)
        | (x["close"] > x["high"] * 1.000001)
        | (x["close"] < x["low"] * 0.999999)
        | (x["volume"] < 0)
    )

    close_ret = x["close"].pct_change(fill_method=None).abs()
    limit = 0.25 if ticker in ETF_TICKERS else 0.60
    bad_jump = close_ret > limit

    # Broad liquid ETFs do not have legitimate unstopped daily moves above the
    # ETF threshold in this sample; spot crypto can move sharply, so its limit
    # is intentionally wider.  The check is causal and uses no future rows.
    extreme_jump = bad_jump
    bad = impossible | extreme_jump

    x["bad_tick"] = bad.astype(bool)
    x.loc[bad, ["open", "high", "low", "close", "volume"]] = np.nan
    x[["open", "high", "low", "close"]] = x[["open", "high", "low", "close"]].ffill(limit=3)
    x["volume"] = x["volume"].fillna(0.0)
    x = x.dropna(subset=["open", "high", "low", "close"])

    report = {
        "rows_in": rows_in,
        "rows_out": int(len(x)),
        "bad_ticks_removed": int(bad.sum()),
        "impossible_ticks": int(impossible.sum()),
        "extreme_jumps": int(extreme_jump.sum()),
        "first_date": str(x.index.min().date()) if len(x) else None,
        "last_date": str(x.index.max().date()) if len(x) else None,
    }
    return x, report


def download_symbol(
    ticker: str,
    cache_dir: Path = DEFAULT_CACHE_DIR,
    refresh: bool = False,
) -> tuple[pd.DataFrame, dict]:
    cache_dir.mkdir(parents=True, exist_ok=True)
    path = cache_dir / _cache_name(ticker)
    if path.exists() and not refresh:
        cached = pd.read_parquet(path)
        quality = {
            "cache": "hit",
            "rows_out": int(len(cached)),
            "bad_ticks_removed": int(cached["bad_tick"].sum()) if "bad_tick" in cached else 0,
        }
        return cached, quality

    raw = yf.download(
        ticker,
        start=CACHE_START,
        end=CACHE_END,
        auto_adjust=True,
        progress=False,
        threads=False,
    )
    flat = _flatten_yfinance_frame(raw, ticker)
    clean, quality = clean_ohlcv(flat, ticker)
    if len(clean) < 500:
        raise ValueError(f"{ticker}: only {len(clean)} clean rows; refusing thin cache")
    clean.to_parquet(path)
    quality["cache"] = "downloaded"
    return clean, quality


def load_symbol_history(
    tickers: Iterable[str] = UNIVERSE,
    cache_dir: Path = DEFAULT_CACHE_DIR,
    refresh: bool = False,
) -> tuple[dict[str, pd.DataFrame], dict]:
    histories: dict[str, pd.DataFrame] = {}
    quality: dict[str, dict] = {}
    for ticker in tickers:
        hist, q = download_symbol(ticker, cache_dir=cache_dir, refresh=refresh)
        histories[ticker] = hist
        quality[ticker] = q
    return histories, quality


def _flat_preinception_fill(series: pd.Series) -> pd.Series:
    """Fill pre-inception slots flat while never backfilling post-inception gaps.

    The flat filler exists only so vectorbt has numeric valuation rows for late-
    inception assets.  `tradable` marks those filler rows false and volume is
    zero, so the candidate cannot allocate there; post-inception missing values
    are filled causally from prior observations only.
    """
    first = series.first_valid_index()
    if first is None:
        return series
    out = series.ffill()
    out.loc[:first] = series.loc[first]
    return out


def align_panel(
    histories: dict[str, pd.DataFrame],
    start: str | pd.Timestamp | None = None,
    end: str | pd.Timestamp | None = None,
) -> dict[str, pd.DataFrame]:
    """Align symbol histories into wide field dataframes.

    Rows are sessions with broad ETF availability. Crypto prices are sampled on
    those same sessions, avoiding weekend/holiday execution artifacts in the
    mixed ETF/crypto portfolio.
    """
    panels: dict[str, pd.DataFrame] = {}
    for field in FIELDS:
        panels[field] = pd.concat(
            {symbol: hist[field] for symbol, hist in histories.items()}, axis=1
        ).sort_index()

    etf_open_mask = panels["close"][ETF_TICKERS].notna().sum(axis=1) >= max(8, len(ETF_TICKERS) // 2)
    panels = {field: panel.loc[etf_open_mask].copy() for field, panel in panels.items()}

    raw_close_present = panels["close"].notna().astype(float)
    bad_ticks = pd.concat(
        {symbol: hist["bad_tick"] for symbol, hist in histories.items()}, axis=1
    ).sort_index()
    bad_ticks = bad_ticks.reindex(panels["close"].index).fillna(False).astype(bool)
    for field in ("open", "high", "low", "close"):
        panels[field] = panels[field].apply(_flat_preinception_fill, axis=0)
    panels["volume"] = panels["volume"].fillna(0.0)
    panels["tradable"] = raw_close_present * (~bad_ticks).astype(float)

    # If an open is absent after causal filling, use the contemporaneous close
    # rather than dropping an otherwise valid session. This affects only isolated
    # vendor gaps; execution lag is still enforced by the evaluator.
    panels["open"] = panels["open"].fillna(panels["close"])

    if start is not None:
        panels = {field: panel.loc[pd.Timestamp(start) :] for field, panel in panels.items()}
    if end is not None:
        panels = {field: panel.loc[: pd.Timestamp(end)] for field, panel in panels.items()}

    panels = {field: panel.dropna(how="all").copy() for field, panel in panels.items()}
    return panels


def load_macro_panel(
    index: pd.Index,
    path: Path = MACRO_PATH,
) -> pd.DataFrame:
    """Return causal macro factors aligned to ``index`` (one-session lag).

    Alignment is ``reindex(index).ffill()`` only -- never backfilled -- then
    ``shift(1)``, so the row dated t holds the last macro print dated on or
    before the previous panel session.  A missing file, a missing ``date``
    column, or any missing factor column yields an all-NaN frame with the
    same index/columns, which candidates must treat as "no macro signal".
    """
    index = pd.DatetimeIndex(index)
    if index.tz is not None:
        index = index.tz_localize(None)
    empty = pd.DataFrame(np.nan, index=index, columns=MACRO_COLUMNS, dtype=float)
    try:
        raw = pd.read_csv(path)
    except (OSError, ValueError):
        return empty
    if "date" not in raw.columns or any(col not in raw.columns for col in MACRO_COLUMNS):
        return empty
    frame = pd.DataFrame(
        {
            col: pd.to_numeric(raw[col], errors="coerce").to_numpy(dtype=float)
            for col in MACRO_COLUMNS
        }
    )
    frame.index = pd.to_datetime(raw["date"], errors="coerce")
    frame = frame.loc[frame.index.notna()].sort_index()
    if frame.index.tz is not None:
        frame.index = frame.index.tz_localize(None)
    frame = frame[~frame.index.duplicated(keep="last")]
    return frame.reindex(index).ffill().shift(1)


def load_universe_panel(
    start: str | pd.Timestamp | None = None,
    end: str | pd.Timestamp | None = None,
    cache_dir: Path = DEFAULT_CACHE_DIR,
    refresh: bool = False,
    write_quality: bool = True,
) -> dict[str, pd.DataFrame]:
    histories, quality = load_symbol_history(cache_dir=cache_dir, refresh=refresh)
    panel = align_panel(histories, start=start, end=end)
    # Build macro on the final (start/end-sliced) panel index so its rows
    # match the OHLCV frames exactly and nothing past ``end`` is attached.
    panel["macro"] = load_macro_panel(panel["close"].index)
    if write_quality:
        QUALITY_PATH.parent.mkdir(parents=True, exist_ok=True)
        quality["panel"] = {
            "rows": int(len(panel["close"])),
            "columns": int(len(panel["close"].columns)),
            "first_date": str(panel["close"].index.min().date()) if len(panel["close"].index) else None,
            "last_date": str(panel["close"].index.max().date()) if len(panel["close"].index) else None,
        }
        QUALITY_PATH.write_text(json.dumps(quality, indent=2, sort_keys=True))
    return panel


if __name__ == "__main__":
    p = load_universe_panel()
    print(f"panel rows={len(p['close'])} cols={len(p['close'].columns)} {p['close'].index.min().date()}..{p['close'].index.max().date()}")
