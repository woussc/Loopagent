from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np
import pandas as pd

REQUIRED_COLUMNS = ("timestamp", "open", "high", "low", "close", "volume")


def generate_deterministic_ohlcv(rows: int = 180, seed: int = 734, start: str = "2024-01-01") -> pd.DataFrame:
    """Generate a deterministic long/flat momentum-friendly daily OHLCV series."""
    if rows < 30:
        raise ValueError("rows must be at least 30")
    rng = np.random.default_rng(seed)
    dates = pd.date_range(start=start, periods=rows, freq="D", tz="UTC")
    seasonal = 0.0018 * np.sin(np.linspace(0, 5.5 * np.pi, rows))
    drift = np.where(np.arange(rows) % 90 < 58, 0.0012, -0.0004)
    noise = rng.normal(0.0, 0.0035, rows)
    returns = drift + seasonal + noise
    close = 100.0 * np.exp(np.cumsum(returns))
    open_ = np.concatenate([[100.0], close[:-1]]) * (1.0 + rng.normal(0.0, 0.0004, rows))
    spread = np.maximum(close, open_) * 0.004
    high = np.maximum(close, open_) + spread
    low = np.minimum(close, open_) - spread
    volume = rng.integers(8_000, 25_000, rows).astype(int)
    return pd.DataFrame(
        {
            "timestamp": dates,
            "open": open_,
            "high": high,
            "low": low,
            "close": close,
            "volume": volume,
        }
    )


def normalize_ohlcv(df: pd.DataFrame) -> pd.DataFrame:
    """Normalize column names/types and enforce OHLCV data validity."""
    out = df.copy()
    out.columns = [str(c).strip().lower() for c in out.columns]
    aliases = {"time": "timestamp", "date": "timestamp", "datetime": "timestamp", "vol": "volume"}
    out = out.rename(columns={k: v for k, v in aliases.items() if k in out.columns})
    missing = [c for c in REQUIRED_COLUMNS if c not in out.columns]
    if missing:
        raise ValueError(f"missing OHLCV columns: {missing}")
    out = out.loc[:, list(REQUIRED_COLUMNS)]
    out["timestamp"] = pd.to_datetime(out["timestamp"], utc=True)
    for col in ("open", "high", "low", "close", "volume"):
        out[col] = pd.to_numeric(out[col], errors="raise")
    out = out.sort_values("timestamp", kind="mergesort").reset_index(drop=True)
    if out[list(REQUIRED_COLUMNS)].isna().any().any():
        raise ValueError("OHLCV contains NaN values")
    if not out["timestamp"].is_monotonic_increasing:
        raise ValueError("timestamps are not monotonically increasing")
    if out["timestamp"].duplicated().any():
        raise ValueError("duplicate timestamps")
    if (out["high"] < out["low"]).any():
        raise ValueError("high below low")
    if ((out["high"] < out[["open", "close"]].max(axis=1)) | (out["low"] > out[["open", "close"]].min(axis=1))).any():
        raise ValueError("high/low do not bound open/close")
    if (out["volume"] <= 0).any():
        raise ValueError("volume must be positive")
    return out


def load_ohlcv_parquet(path: str | Path) -> pd.DataFrame:
    return normalize_ohlcv(pd.read_parquet(path))


def ohlcv_hash(df: pd.DataFrame) -> str:
    clean = normalize_ohlcv(df)
    payload = clean.to_csv(index=False, float_format="%.10f").encode()
    return hashlib.sha256(payload).hexdigest()
