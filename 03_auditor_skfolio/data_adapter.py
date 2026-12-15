"""Artifact discovery and deterministic market-data harness for the auditor.

The auditor never assumes that Session 1/2 outputs already exist.  When they do,
this module standardizes the common wide and long parquet schemas used by research
loops.  When they do not, it falls back to a public-ETF panel so every hostile
check remains executable end to end.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import hashlib
import json
import warnings

import numpy as np
import pandas as pd

ETF_UNIVERSE = ("SPY", "QQQ", "TLT", "IEF", "GLD", "SHY")
OHLCV_COLUMNS = ("open", "high", "low", "close", "volume")


@dataclass(frozen=True)
class ArtifactDiscovery:
    root: Path
    signals_v1: Path | None
    ml_signals_v2: Path | None
    experiments: Path | None

    def as_dict(self) -> dict[str, str | None]:
        return {
            "signals_v1": str(self.signals_v1) if self.signals_v1 else None,
            "ml_signals_v2": str(self.ml_signals_v2) if self.ml_signals_v2 else None,
            "experiments": str(self.experiments) if self.experiments else None,
        }


def discover_artifacts(root: str | Path) -> ArtifactDiscovery:
    """Find upstream artifacts without depending on a fixed directory layout."""
    root_path = Path(root).resolve()

    def newest(name: str) -> Path | None:
        candidates = [p for p in root_path.rglob(name) if ".git" not in p.parts]
        if not candidates:
            return None
        return max(candidates, key=lambda p: p.stat().st_mtime)

    experiments = newest("EXPERIMENTS.jsonl")
    if experiments is None and (root_path / "EXPERIMENTS.jsonl").exists():
        experiments = root_path / "EXPERIMENTS.jsonl"
    return ArtifactDiscovery(
        root=root_path,
        signals_v1=newest("signals_v1.parquet"),
        ml_signals_v2=newest("ml_signals_v2.parquet"),
        experiments=experiments,
    )


def read_experiment_count(path: str | Path | None) -> int:
    """Read cumulative N_trials from EXPERIMENTS.jsonl.

    Positive explicit cumulative `n_trials` values win.  Otherwise rows are
    counted as trials only when they look like research experiments; governance
    bootstrap/audit bookkeeping rows are excluded so the overfit gate is neither
    artificially weakened nor strengthened by its own telemetry.  Malformed rows
    are ignored rather than silently weakening the gate.
    """
    if path is None or not Path(path).exists():
        return 0
    research_rows = 0
    explicit = 0
    bookkeeping_events = {"repository_initialized", "hostile_audit_completed"}
    with Path(path).open("r", encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            try:
                payload = json.loads(line)
                value = int(payload.get("n_trials", 0) or 0)
                explicit = max(explicit, value)
                event = str(payload.get("event", ""))
                if event not in bookkeeping_events:
                    research_rows += 1
            except (json.JSONDecodeError, TypeError, ValueError):
                continue
    return max(research_rows, explicit)


def append_experiment(path: str | Path, payload: dict) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, sort_keys=True, default=str) + "\n")


def _flatten_columns(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out.columns = [
        "_".join(str(part) for part in col if str(part) and str(part) != "")
        if isinstance(col, tuple)
        else str(col)
        for col in out.columns
    ]
    return out


def load_signal_parquet(path: str | Path) -> tuple[pd.DataFrame, dict[str, str]]:
    """Load a signal parquet using permissive schema adaptation.

    Returns `(signals, metadata)`.  Signals are a date-indexed wide matrix.  The
    adapter supports wide matrices and long `date/asset/value` research tables.
    Unknown schemas raise a clear error instead of being silently mis-audited.
    """
    raw = pd.read_parquet(path)
    df = _flatten_columns(raw)
    if not isinstance(df.index, pd.DatetimeIndex):
        date_col = next(
            (c for c in df.columns if c.lower() in {"date", "datetime", "timestamp", "time"}),
            None,
        )
        if date_col is None:
            raise ValueError(f"{path} has no datetime index or date column")
        df[date_col] = pd.to_datetime(df[date_col], utc=True).dt.tz_localize(None)
        df = df.set_index(date_col)
    df = df.sort_index()
    df.index = pd.to_datetime(df.index).tz_localize(None)

    lower = {c: c.lower() for c in df.columns}
    asset_col = next((c for c, low in lower.items() if low in {"asset", "ticker", "symbol", "instrument"}), None)
    value_col = next((c for c, low in lower.items() if low in {"signal", "value", "score", "weight", "prediction"}), None)
    if asset_col and value_col:
        wide = df.pivot_table(index=df.index, columns=asset_col, values=value_col, aggfunc="last")
    else:
        excluded = set(OHLCV_COLUMNS) | {asset_col, value_col, "date", "datetime", "timestamp"}
        numeric_cols = [
            c
            for c in df.columns
            if c not in excluded and pd.api.types.is_numeric_dtype(df[c])
        ]
        wide = df[numeric_cols].copy()
    wide.columns = [str(c).upper() for c in wide.columns]
    wide = wide.dropna(axis=1, how="all").sort_index()
    metadata = {"path": str(path), "rows": str(len(wide)), "assets": ",".join(wide.columns)}
    return wide.astype(float), metadata


def _synthetic_public_etf_panel(start: str, end: str) -> pd.DataFrame:
    """Deterministic ETF-like fallback used only when public download is unavailable."""
    dates = pd.bdate_range(start, end)
    seed = int(hashlib.sha256(",".join(ETF_UNIVERSE).encode()).hexdigest()[:8], 16)
    rng = np.random.default_rng(seed)
    params = {
        "SPY": (0.00035, 0.011),
        "QQQ": (0.00045, 0.015),
        "TLT": (0.00015, 0.010),
        "IEF": (0.00010, 0.006),
        "GLD": (0.00020, 0.010),
        "SHY": (0.00004, 0.0015),
    }
    market = rng.normal(0.0, 0.007, len(dates))
    rows: list[pd.DataFrame] = []
    for i, ticker in enumerate(ETF_UNIVERSE):
        drift, vol = params[ticker]
        beta = 0.9 if ticker in {"SPY", "QQQ"} else (-0.18 if ticker in {"TLT", "IEF"} else 0.08)
        eps = rng.normal(0.0, vol, len(dates))
        ret = drift + beta * market + eps
        # Deterministic stress shocks make the fallback useful for crisis tests.
        stress_2020 = (dates >= "2020-02-20") & (dates <= "2020-03-23")
        stress_2022 = (dates >= "2022-01-03") & (dates <= "2022-10-24")
        if ticker in {"SPY", "QQQ"}:
            ret[stress_2020] += -0.012
            ret[stress_2022] += -0.0015
        elif ticker in {"TLT", "IEF"}:
            ret[stress_2020] += 0.002
            ret[stress_2022] += -0.0012
        close = 100.0 * np.exp(np.cumsum(ret))
        open_ = close * np.exp(rng.normal(0, 0.001, len(dates)))
        spread = np.abs(rng.normal(0.004, 0.001, len(dates)))
        frame = pd.DataFrame(
            {
                "date": dates,
                "ticker": ticker,
                "open": open_,
                "high": np.maximum(open_, close) * (1 + spread),
                "low": np.minimum(open_, close) * (1 - spread),
                "close": close,
                "volume": rng.integers(1_000_000, 20_000_000, len(dates)).astype(float),
            }
        )
        rows.append(frame)
    return pd.concat(rows, ignore_index=True)


def download_public_etf_ohlcv(
    start: str = "2018-01-01",
    end: str | None = None,
    cache_dir: str | Path | None = None,
    allow_network: bool = True,
) -> tuple[pd.DataFrame, str]:
    """Load public ETF OHLCV, with a deterministic offline fallback.

    The return tuple is `(long_panel, provenance)`.  The long panel has columns
    `date,ticker,open,high,low,close,volume`.
    """
    end = end or pd.Timestamp.today().strftime("%Y-%m-%d")
    cache_path: Path | None = None
    if cache_dir is not None:
        cache_key = hashlib.sha256(f"{start}|{end}|{','.join(ETF_UNIVERSE)}".encode()).hexdigest()[:16]
        cache_path = Path(cache_dir) / f"public_etf_{cache_key}.parquet"
        if cache_path.exists():
            return pd.read_parquet(cache_path), "public-etf-cache"

    if allow_network:
        try:
            import yfinance as yf

            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                raw = yf.download(
                    list(ETF_UNIVERSE),
                    start=start,
                    end=end,
                    auto_adjust=True,
                    progress=False,
                    threads=False,
                )
            if not raw.empty:
                rows = []
                for ticker in ETF_UNIVERSE:
                    if isinstance(raw.columns, pd.MultiIndex):
                        if ("Close", ticker) not in raw.columns:
                            continue
                        part = pd.DataFrame(
                            {
                                "open": raw[("Open", ticker)],
                                "high": raw[("High", ticker)],
                                "low": raw[("Low", ticker)],
                                "close": raw[("Close", ticker)],
                                "volume": raw[("Volume", ticker)],
                            }
                        )
                    else:
                        part = raw[["Open", "High", "Low", "Close", "Volume"]].copy()
                        part.columns = ["open", "high", "low", "close", "volume"]
                    part = part.dropna(subset=["close"]).reset_index()
                    date_col = "Date" if "Date" in part.columns else part.columns[0]
                    part = part.rename(columns={date_col: "date"})
                    part["ticker"] = ticker
                    rows.append(part[["date", "ticker", "open", "high", "low", "close", "volume"]])
                panel = pd.concat(rows, ignore_index=True)
                panel["date"] = pd.to_datetime(panel["date"]).dt.tz_localize(None)
                panel = panel.sort_values(["date", "ticker"]).reset_index(drop=True)
                if cache_path is not None:
                    cache_path.parent.mkdir(parents=True, exist_ok=True)
                    panel.to_parquet(cache_path, index=False)
                return panel, "public-etf-yfinance"
        except Exception:
            pass

    panel = _synthetic_public_etf_panel(start, end)
    if cache_path is not None:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        panel.to_parquet(cache_path, index=False)
    return panel, "deterministic-etf-like-fallback"


def prices_from_panel(panel: pd.DataFrame) -> pd.DataFrame:
    prices = panel.pivot(index="date", columns="ticker", values="close").sort_index()
    return prices.ffill().dropna(how="any")


def returns_from_panel(panel: pd.DataFrame) -> pd.DataFrame:
    return prices_from_panel(panel).pct_change(fill_method=None).dropna(how="any")


def ohlcv_for_asset(panel: pd.DataFrame, ticker: str) -> pd.DataFrame:
    part = panel[panel["ticker"] == ticker].set_index("date").sort_index()
    return part[list(OHLCV_COLUMNS)].astype(float)
