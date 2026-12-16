"""Build a Qlib binary daily dataset directly from public OHLCV data.

The official Qlib example datasets are intentionally not used.  This script
downloads adjusted daily OHLCV bars with yfinance, stores auditable CSV source
files, and writes Qlib's native calendar/instrument/feature binary layout.
"""

from __future__ import annotations

import argparse
import json
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd
import yfinance as yf

ETFS = [
    "SPY", "QQQ", "IWM", "DIA", "VTI", "VOO", "IVV", "RSP", "SCHD", "VUG",
    "VTV", "IWF", "IWD", "EFA", "EEM", "TLT", "IEF", "LQD", "HYG", "GLD",
    "SLV", "XLF", "XLE", "XLK", "XLV", "XLI", "XLP", "XLU", "XLY", "XBI",
]

EQUITIES = [
    "AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "META", "AVGO", "JPM", "XOM", "UNH",
    "COST", "HD", "PG", "MA", "LLY", "ABBV", "BAC", "KO", "PEP", "CVX",
    "MRK", "ABT", "WMT", "NFLX", "ORCL", "TMO", "MCD", "CSCO", "AMD", "PFE",
]

DEFAULT_SYMBOLS = ETFS + EQUITIES
DEFAULT_START = "2015-01-01"
# yfinance's end is exclusive; the requested investment horizon ends on 2026-12-01.
DEFAULT_END_EXCLUSIVE = "2026-12-02"
FIELDS = ["open", "high", "low", "close", "volume", "amount", "vwap", "factor"]


@dataclass
class SymbolBuildResult:
    symbol: str
    rows: int
    start: str | None
    end: str | None
    csv_path: str
    status: str
    error: str | None = None


def _flatten_yfinance_frame(raw: pd.DataFrame) -> pd.DataFrame:
    if raw.empty:
        return raw
    df = raw.copy()
    if isinstance(df.columns, pd.MultiIndex):
        # yfinance>=1.x returns (Price, Ticker) even for a single ticker.
        df.columns = [str(parts[0]).lower() for parts in df.columns]
    else:
        df.columns = [str(c).lower().replace(" ", "_") for c in df.columns]
    df = df.reset_index()
    df.columns = [str(c).lower().replace(" ", "_") for c in df.columns]
    date_col = "date" if "date" in df.columns else "datetime"
    df = df.rename(columns={date_col: "date", "adj_close": "adjclose"})
    return df


def download_symbol(symbol: str, start: str, end: str, source_dir: Path, force: bool = False) -> SymbolBuildResult:
    csv_path = source_dir / f"{symbol.lower()}.csv"
    if csv_path.exists() and not force:
        try:
            cached = pd.read_csv(csv_path, parse_dates=["date"])
            if not cached.empty and cached["date"].min() <= pd.Timestamp(start) and cached["date"].max() >= pd.Timestamp("2026-12-01"):
                return SymbolBuildResult(symbol, len(cached), str(cached.date.min().date()), str(cached.date.max().date()), str(csv_path), "cached")
        except Exception:
            pass

    last_error: Exception | None = None
    for attempt in range(3):
        try:
            raw = yf.download(
                symbol,
                start=start,
                end=end,
                auto_adjust=False,
                actions=False,
                progress=False,
                threads=False,
                timeout=30,
            )
            df = _flatten_yfinance_frame(raw)
            if df.empty:
                raise ValueError("empty yfinance response")
            required = {"date", "open", "high", "low", "close", "volume"}
            missing = sorted(required - set(df.columns))
            if missing:
                raise ValueError(f"missing columns: {missing}")
            keep_cols = ["date", "open", "high", "low", "close", "volume"] + (["adjclose"] if "adjclose" in df.columns else [])
            df = df[keep_cols].dropna(subset=["open", "high", "low", "close"])
            df["date"] = pd.to_datetime(df["date"]).dt.tz_localize(None)
            df = df.drop_duplicates("date").sort_values("date")
            for col in ["open", "high", "low", "close", "volume"]:
                df[col] = pd.to_numeric(df[col], errors="coerce")
            df = df.dropna(subset=["open", "high", "low", "close"])
            # Adjust OHLC for splits/dividends and scale volume by the inverse
            # split factor so price * volume remains economically comparable.
            # This matters for long histories containing large stock splits.
            if "adjclose" in df.columns:
                adj_factor = (pd.to_numeric(df["adjclose"], errors="coerce") / df["close"].replace(0, np.nan)).fillna(1.0)
            else:
                adj_factor = pd.Series(1.0, index=df.index)
            for col in ["open", "high", "low", "close"]:
                df[col] = df[col] * adj_factor
            df["volume"] = df["volume"] / adj_factor.replace(0, np.nan).fillna(1.0)
            # Daily OHLCV has no true consolidated VWAP.  Use the standard OHLC4
            # approximation consistently; amount is therefore an approximation too.
            df["vwap"] = (df["open"] + df["high"] + df["low"] + df["close"]) / 4.0
            df["amount"] = df["vwap"] * df["volume"]
            # Prices are already adjusted; a unit factor makes that explicit to Qlib.
            df["factor"] = 1.0
            df["symbol"] = symbol.upper()
            df = df[["date", "symbol", *FIELDS]]
            source_dir.mkdir(parents=True, exist_ok=True)
            df.to_csv(csv_path, index=False)
            return SymbolBuildResult(symbol, len(df), str(df.date.min().date()), str(df.date.max().date()), str(csv_path), "downloaded")
        except Exception as exc:  # yfinance raises heterogeneous network/parser exceptions
            last_error = exc
            time.sleep(2 * (attempt + 1))
    return SymbolBuildResult(symbol, 0, None, None, str(csv_path), "failed", str(last_error))


def load_source_frames(source_dir: Path, symbols: Iterable[str]) -> dict[str, pd.DataFrame]:
    frames: dict[str, pd.DataFrame] = {}
    for symbol in symbols:
        path = source_dir / f"{symbol.lower()}.csv"
        if not path.exists():
            continue
        df = pd.read_csv(path, parse_dates=["date"])
        if df.empty:
            continue
        df["symbol"] = symbol.upper()
        frames[symbol.upper()] = df
    return frames


def write_qlib_binary(frames: dict[str, pd.DataFrame], qlib_dir: Path) -> dict:
    """Write Qlib's native binary layout without using Qlib's disabled demo data.

    Layout written:
      calendars/day.txt
      instruments/all.txt
      features/<symbol>/<field>.day.bin

    Each feature binary starts with the float32 calendar index of the first row,
    followed by little-endian float32 values aligned to the complete calendar.
    This mirrors microsoft/qlib's `scripts/dump_bin.py` writer.
    """
    if not frames:
        raise ValueError("no source frames available")
    qlib_dir.mkdir(parents=True, exist_ok=True)
    for sub in ["calendars", "instruments", "features"]:
        (qlib_dir / sub).mkdir(parents=True, exist_ok=True)

    all_dates = sorted(set().union(*(set(df["date"]) for df in frames.values())))
    if not all_dates:
        raise ValueError("empty calendar")
    calendar_index = {pd.Timestamp(d): i for i, d in enumerate(all_dates)}

    with (qlib_dir / "calendars" / "day.txt").open("w", encoding="utf-8") as f:
        for d in all_dates:
            f.write(pd.Timestamp(d).strftime("%Y-%m-%d") + "\n")

    # Qlib daily backtests use future=True so that each terminal [day,next_day)
    # interval has a right endpoint.  The future file is a superset of the
    # observed calendar plus weekdays beyond the data horizon; it is calendar
    # metadata only and does not add market observations.
    future_dates = list(pd.bdate_range(pd.Timestamp(all_dates[-1]) + pd.Timedelta(days=1), periods=30))
    with (qlib_dir / "calendars" / "day_future.txt").open("w", encoding="utf-8") as f:
        for d in sorted(set(pd.Timestamp(x) for x in all_dates).union(future_dates)):
            f.write(d.strftime("%Y-%m-%d") + "\n")

    instrument_rows = []
    total_values = 0
    for symbol, df in sorted(frames.items()):
        df = df.drop_duplicates("date").sort_values("date").set_index("date")
        start, end = df.index.min(), df.index.max()
        instrument_rows.append(f"{symbol.upper()}\t{start:%Y-%m-%d}\t{end:%Y-%m-%d}")
        feature_dir = qlib_dir / "features" / symbol.lower()
        feature_dir.mkdir(parents=True, exist_ok=True)
        df = df.copy()
        df["factor"] = 1.0
        aligned = df.reindex(pd.DatetimeIndex(all_dates))
        # `aligned` already contains leading calendar padding, so its first
        # element is calendar index zero.  Using the first nonzero/valid row as
        # the offset would double-apply that offset and shift late symbols.
        first_idx = 0
        for field in FIELDS:
            values = pd.to_numeric(aligned[field], errors="coerce").to_numpy(dtype=np.float32)
            payload = np.concatenate(([np.float32(first_idx)], values)).astype("<f4", copy=False)
            payload.tofile(feature_dir / f"{field}.day.bin")
            total_values += int(np.isfinite(values).sum())

    with (qlib_dir / "instruments" / "all.txt").open("w", encoding="utf-8") as f:
        f.write("\n".join(instrument_rows) + "\n")

    return {
        "symbols": sorted(frames),
        "calendar_start": str(pd.Timestamp(all_dates[0]).date()),
        "calendar_end": str(pd.Timestamp(all_dates[-1]).date()),
        "calendar_rows": len(all_dates),
        "finite_feature_values": total_values,
    }


def validate_with_qlib(qlib_dir: Path, symbols: list[str]) -> dict:
    import qlib
    from qlib.data import D

    qlib.init(provider_uri=str(qlib_dir.resolve()), region="us")
    sample = symbols[: min(3, len(symbols))]
    data = D.features(sample, ["$close", "$volume"], start_time="2024-01-02", end_time="2024-01-10")
    if data.empty:
        raise RuntimeError("Qlib validation query returned no rows")
    return {"validation_rows": int(len(data)), "validation_columns": list(map(str, data.columns))}


def parse_args() -> argparse.Namespace:
    root = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", default=DEFAULT_START)
    parser.add_argument("--end", default=DEFAULT_END_EXCLUSIVE, help="exclusive download end date")
    parser.add_argument("--source-dir", type=Path, default=root / "data" / "source")
    parser.add_argument("--qlib-dir", type=Path, default=root / "data" / "qlib_bin")
    parser.add_argument("--symbols", default=",".join(DEFAULT_SYMBOLS), help="comma-separated symbols")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--no-validate", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    symbols = [s.strip().upper() for s in args.symbols.split(",") if s.strip()]
    args.source_dir.mkdir(parents=True, exist_ok=True)
    args.qlib_dir.mkdir(parents=True, exist_ok=True)

    results: list[SymbolBuildResult] = []
    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        futures = {pool.submit(download_symbol, s, args.start, args.end, args.source_dir, args.force): s for s in symbols}
        for fut in as_completed(futures):
            result = fut.result()
            results.append(result)
            print(f"{result.symbol}: {result.status} rows={result.rows} {result.error or ''}", flush=True)

    failed = [r for r in results if r.status == "failed"]
    frames = load_source_frames(args.source_dir, [r.symbol for r in results if r.rows])
    manifest = write_qlib_binary(frames, args.qlib_dir)
    manifest["download_results"] = [asdict(r) for r in sorted(results, key=lambda x: x.symbol)]
    manifest["failed_symbols"] = [r.symbol for r in failed]
    manifest["fields"] = FIELDS
    manifest["price_adjustment"] = "OHLC adjusted by Adj Close/Close; volume inverse-adjusted; vwap is OHLC4 approximation"
    if not args.no_validate and frames:
        manifest["qlib_validation"] = validate_with_qlib(args.qlib_dir, sorted(frames))

    manifest_path = args.qlib_dir / "build_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in manifest.items() if k != "download_results"}, indent=2), flush=True)
    if failed:
        print(f"WARNING: {len(failed)} symbols failed: {[r.symbol for r in failed]}", flush=True)
    return 0 if frames else 1


if __name__ == "__main__":
    raise SystemExit(main())
