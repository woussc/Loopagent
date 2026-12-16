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
import shutil
import subprocess
import warnings

import numpy as np
import pandas as pd

ETF_UNIVERSE = ("SPY", "QQQ", "TLT", "IEF", "GLD", "SHY")
OHLCV_COLUMNS = ("open", "high", "low", "close", "volume")


def artifact_recency_epoch(path: str | Path) -> int:
    """Return the upstream commit epoch recorded beside a materialized artifact."""
    meta_path = Path(str(path) + ".meta.json")
    try:
        return int(json.loads(meta_path.read_text(encoding="utf-8")).get("committed_at", 0) or 0)
    except (OSError, json.JSONDecodeError, TypeError, ValueError):
        return 0


def remote_branch_refs(root: str | Path) -> list[str]:
    """List remote branch refs, newest branch commits first."""
    root_path = Path(root).resolve()
    fallback = ["origin/main", "origin/session-1-autoresearch-vector", "origin/session-2-qlib-rd-loop"]
    try:
        proc = subprocess.run(
            [
                "git",
                "for-each-ref",
                "--sort=-committerdate",
                "--format=%(refname:short)",
                "refs/remotes/origin",
            ],
            cwd=root_path,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            check=True,
        )
    except (subprocess.CalledProcessError, FileNotFoundError):
        return fallback
    refs = [line.strip() for line in proc.stdout.splitlines() if line.strip() and line.strip() != "origin/HEAD"]
    return refs or fallback


def git_path_commit_epoch(root: str | Path, ref: str, path: str) -> int:
    try:
        value = subprocess.check_output(
            ["git", "log", "-1", "--format=%ct", ref, "--", path],
            cwd=root,
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
        return int(value or 0)
    except (subprocess.CalledProcessError, FileNotFoundError, ValueError):
        return 0


SESSION1_REFS = {"main", "session-1-autoresearch-vector"}
SESSION2_REFS = {"main", "session-2-qlib-rd-loop"}
TRUSTED_ARTIFACT_REFS = {
    "signals_v1.parquet": SESSION1_REFS,
    "signals_v2.parquet": SESSION1_REFS,
    "strategy_candidate.py": SESSION1_REFS,
    "ml_signals_v2.parquet": SESSION2_REFS,
    "EXPERIMENTS.jsonl": SESSION1_REFS | SESSION2_REFS,
}


def trusted_artifact_ref(ref: str, path: str | Path) -> bool:
    """Return whether a branch is authoritative for a named evidence artifact.

    Artifact names are security-sensitive evidence inputs.  Dynamic sibling-branch
    discovery may scan every remote ref, but only the research branch that owns a
    artifact family (or `main` after merge) may supply it to the auditor.
    """
    branch = ref.removeprefix("origin/")
    allowed = TRUSTED_ARTIFACT_REFS.get(Path(path).name, set())
    return branch in allowed


@dataclass(frozen=True)
class ArtifactDiscovery:
    root: Path
    signals_v1: Path | None
    signals_v2: Path | None
    ml_signals_v2: Path | None
    experiments: Path | None

    def as_dict(self) -> dict[str, str | None]:
        return {
            "signals_v1": str(self.signals_v1) if self.signals_v1 else None,
            "signals_v2": str(self.signals_v2) if self.signals_v2 else None,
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
        return max(candidates, key=lambda p: (artifact_recency_epoch(p), p.stat().st_mtime))

    experiment_candidates = [p for p in root_path.rglob("EXPERIMENTS.jsonl") if ".git" not in p.parts]
    if not experiment_candidates and (root_path / "EXPERIMENTS.jsonl").exists():
        experiment_candidates = [root_path / "EXPERIMENTS.jsonl"]
    experiments = None
    if experiment_candidates:
        # Prefer the richest cumulative trial log over whichever file happened to
        # be materialized most recently; ties fall back to recency.
        experiments = max(
            experiment_candidates,
            key=lambda p: (
                parameterized_experiment_count(p),
                read_experiment_count(p),
                artifact_recency_epoch(p),
                p.stat().st_mtime,
            ),
        )
    return ArtifactDiscovery(
        root=root_path,
        signals_v1=newest("signals_v1.parquet"),
        signals_v2=newest("signals_v2.parquet"),
        ml_signals_v2=newest("ml_signals_v2.parquet"),
        experiments=experiments,
    )


def latest_session1_signal(discovery: ArtifactDiscovery) -> Path | None:
    """Select Session 1's currently valid signal artifact.

    `signals_v2.parquet` is by definition the single policy-permitted superseding
    holdout artifact.  When it exists it must win even if discovered locally
    without commit metadata; comparing timestamps could otherwise resurrect the
    invalidated v1 evidence.  `signals_v1.parquet` remains the normal fallback
    when no superseding artifact exists.
    """
    return discovery.signals_v2 or discovery.signals_v1


def clear_materialized_artifacts(out_root: str | Path) -> None:
    """Delete stale branch evidence while preserving reusable market-data caches."""
    root = Path(out_root)
    if not root.exists():
        return
    for child in root.iterdir():
        if child.is_file() and child.name.startswith("asset_ohlcv_") and (
            child.suffix == ".parquet" or child.name.endswith(".parquet.meta.json")
        ):
            continue
        if child.is_dir() and not child.is_symlink():
            shutil.rmtree(child)
        else:
            child.unlink()


def materialize_branch_artifacts(
    root: str | Path,
    output_dir: str | Path,
    refs: tuple[str, ...] | None = None,
    names: tuple[str, ...] = ("signals_v1.parquet", "signals_v2.parquet", "ml_signals_v2.parquet", "EXPERIMENTS.jsonl"),
) -> list[Path]:
    """Copy named artifacts out of upstream git refs into an ignored local cache.

    Session branches often advance independently before their artifacts are
    merged.  The auditor must not require a checkout or merge just to inspect
    them, so it reads branch objects directly with `git show`.  Missing refs or
    files are simply skipped; the public-ETF harness remains the fallback.
    """
    root_path = Path(root).resolve()
    out_root = Path(output_dir)
    if refs is None:
        refs = tuple(remote_branch_refs(root_path))
    # Remove stale materializations first: an artifact deleted or superseded upstream
    # must not survive in the ignored cache and be mistaken for the latest output.
    # Downloaded asset-price caches are keyed by ticker/date range and are reusable,
    # including by intentional offline reruns, so they are not branch evidence.
    clear_materialized_artifacts(out_root)
    out_root.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for ref in refs:
        try:
            subprocess.run(
                ["git", "rev-parse", "--verify", ref],
                cwd=root_path,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=True,
            )
            listing = subprocess.check_output(
                ["git", "ls-tree", "-r", "--name-only", ref],
                cwd=root_path,
                text=True,
            )
        except (subprocess.CalledProcessError, FileNotFoundError):
            continue
        ref_safe = ref.replace("origin/", "").replace("/", "_")
        for path in listing.splitlines():
            if Path(path).name not in names or not trusted_artifact_ref(ref, path):
                continue
            try:
                payload = subprocess.check_output(["git", "show", f"{ref}:{path}"], cwd=root_path)
            except subprocess.CalledProcessError:
                continue
            target = out_root / ref_safe / Path(path).name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(payload)
            committed_at = git_path_commit_epoch(root_path, ref, path)
            Path(str(target) + ".meta.json").write_text(
                json.dumps({"ref": ref, "branch_path": path, "committed_at": committed_at}, sort_keys=True),
                encoding="utf-8",
            )
            written.append(target)
    return written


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
                value = 0
                for key in ("n_trials", "N_trials", "N_trials_cumulative"):
                    try:
                        value = max(value, int(payload.get(key, 0) or 0))
                    except (TypeError, ValueError):
                        continue
                explicit = max(explicit, value)
                event = str(payload.get("event", ""))
                if event not in bookkeeping_events:
                    research_rows += 1
            except (json.JSONDecodeError, TypeError, ValueError):
                continue
    return explicit if explicit > 0 else research_rows


def parameterized_experiment_count(path: str | Path | None) -> int:
    """Count rows carrying concrete trial parameters.

    This is used only to choose among competing EXPERIMENTS.jsonl files.  The
    auditor's own summary rows may copy cumulative `n_trials`, but they do not
    contain enough information to reconstruct the research search space.
    """
    if path is None or not Path(path).exists():
        return 0
    count = 0
    with Path(path).open("r", encoding="utf-8") as handle:
        for line in handle:
            try:
                payload = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(payload.get("params"), dict) and payload["params"]:
                count += 1
    return count


def read_experiment_rows(path: str | Path | None) -> list[dict]:
    if path is None or not Path(path).exists():
        return []
    rows: list[dict] = []
    with Path(path).open("r", encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return rows


def experiment_file_candidates(root: str | Path) -> list[Path]:
    root_path = Path(root).resolve()
    candidates = [p for p in root_path.rglob("EXPERIMENTS.jsonl") if ".git" not in p.parts]
    root_file = root_path / "EXPERIMENTS.jsonl"
    if root_file.exists() and root_file not in candidates:
        candidates.append(root_file)
    return sorted(set(candidates), key=lambda p: (len(p.parts), str(p)))


def max_experiment_count(paths: list[str | Path]) -> tuple[int, Path | None]:
    best_count = 0
    best_path: Path | None = None
    best_key = (-1, -1, -1, "")
    for candidate in paths:
        path = Path(candidate)
        count = read_experiment_count(path)
        # Prefer logs that can actually reconstruct trials; bookkeeping files can
        # copy cumulative counts and otherwise tie on recency.
        key = (parameterized_experiment_count(path), count, artifact_recency_epoch(path), str(path))
        if key > best_key:
            best_key = key
            best_count = count
            best_path = path
    return best_count, best_path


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
    value_col = next((c for c, low in lower.items() if low in {"signal", "value", "score", "weight", "prediction", "ensemble"}), None)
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


def panel_missing_tickers(panel: pd.DataFrame, tickers: list[str] | tuple[str, ...]) -> list[str]:
    if panel is None or panel.empty or "ticker" not in panel.columns:
        return [str(t).upper() for t in tickers]
    present = {str(t).upper() for t in panel["ticker"].dropna().unique()}
    return [str(t).upper() for t in tickers if str(t).upper() not in present]


def write_panel_cache_if_complete(cache_path: Path, panel: pd.DataFrame, tickers: list[str] | tuple[str, ...], provenance: str) -> bool:
    if panel_missing_tickers(panel, tickers):
        return False
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    panel.to_parquet(cache_path, index=False)
    Path(str(cache_path) + ".meta.json").write_text(
        json.dumps({"provenance": provenance}, sort_keys=True), encoding="utf-8"
    )
    return True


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
    cached_panel: pd.DataFrame | None = None
    cached_provenance: str | None = None
    if cache_dir is not None:
        cache_key = hashlib.sha256(f"{start}|{end}|{','.join(ETF_UNIVERSE)}".encode()).hexdigest()[:16]
        cache_path = Path(cache_dir) / f"public_etf_{cache_key}.parquet"
        if cache_path.exists():
            try:
                cached_panel = pd.read_parquet(cache_path)
                meta_path = Path(str(cache_path) + ".meta.json")
                cached_provenance = json.loads(meta_path.read_text(encoding="utf-8")).get("provenance") if meta_path.exists() else None
            except (OSError, json.JSONDecodeError, TypeError, ValueError):
                cached_panel = None
                cached_provenance = None
            if cached_panel is not None and (cached_provenance == "public-etf-yfinance" or not allow_network):
                return cached_panel, cached_provenance or "public-etf-cache-unknown"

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
                missing = panel_missing_tickers(panel, ETF_UNIVERSE)
                if missing and cached_panel is not None and not panel_missing_tickers(cached_panel, ETF_UNIVERSE):
                    return cached_panel, cached_provenance or "public-etf-cache-unknown"
                if cache_path is not None and not missing:
                    write_panel_cache_if_complete(cache_path, panel, ETF_UNIVERSE, "public-etf-yfinance")
                return panel, "public-etf-yfinance" + ("-partial" if missing else "")
        except Exception:
            pass

    if cached_panel is not None:
        return cached_panel, cached_provenance or "public-etf-cache-unknown"

    panel = _synthetic_public_etf_panel(start, end)
    if cache_path is not None:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        panel.to_parquet(cache_path, index=False)
        Path(str(cache_path) + ".meta.json").write_text(
            json.dumps({"provenance": "deterministic-etf-like-fallback"}, sort_keys=True), encoding="utf-8"
        )
    return panel, "deterministic-etf-like-fallback"


def download_asset_ohlcv(
    tickers: list[str] | tuple[str, ...],
    start: str,
    end: str | None,
    cache_dir: str | Path | None = None,
    allow_network: bool = True,
) -> tuple[pd.DataFrame, str]:
    """Download or synthesize OHLCV for an arbitrary signal-asset universe."""
    tickers = tuple(str(t).upper() for t in tickers)
    end = end or pd.Timestamp.today().strftime("%Y-%m-%d")
    cache_path: Path | None = None
    cached_panel: pd.DataFrame | None = None
    cached_provenance: str | None = None
    if cache_dir is not None:
        key = hashlib.sha256(f"{start}|{end}|{','.join(tickers)}".encode()).hexdigest()[:16]
        cache_path = Path(cache_dir) / f"asset_ohlcv_{key}.parquet"
        if cache_path.exists():
            try:
                cached_panel = pd.read_parquet(cache_path)
                meta_path = Path(str(cache_path) + ".meta.json")
                cached_provenance = json.loads(meta_path.read_text(encoding="utf-8")).get("provenance") if meta_path.exists() else None
            except (OSError, json.JSONDecodeError, TypeError, ValueError):
                cached_panel = None
                cached_provenance = None
            # Authenticated market-data cache is reusable online.  Synthetic or
            # legacy unknown cache may be used offline/as a last resort, but an
            # online run must first attempt to replace it with real prices.
            if cached_panel is not None and (cached_provenance == "asset-yfinance" or not allow_network):
                return cached_panel, cached_provenance or "asset-cache-unknown"

    if allow_network:
        try:
            import yfinance as yf

            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                raw = yf.download(
                    list(tickers),
                    start=start,
                    end=end,
                    auto_adjust=True,
                    progress=False,
                    threads=True,
                )
            if not raw.empty:
                rows = []
                for ticker in tickers:
                    if not isinstance(raw.columns, pd.MultiIndex) or ("Close", ticker) not in raw.columns:
                        continue
                    part = pd.DataFrame(
                        {
                            "open": raw[("Open", ticker)],
                            "high": raw[("High", ticker)],
                            "low": raw[("Low", ticker)],
                            "close": raw[("Close", ticker)],
                            "volume": raw[("Volume", ticker)],
                        }
                    ).dropna(subset=["close"]).reset_index()
                    if part.empty:
                        continue
                    date_col = "Date" if "Date" in part.columns else part.columns[0]
                    part = part.rename(columns={date_col: "date"})
                    part["ticker"] = ticker
                    rows.append(part[["date", "ticker", "open", "high", "low", "close", "volume"]])
                if rows:
                    panel = pd.concat(rows, ignore_index=True)
                    panel["date"] = pd.to_datetime(panel["date"]).dt.tz_localize(None)
                    panel = panel.sort_values(["date", "ticker"]).reset_index(drop=True)
                    missing = panel_missing_tickers(panel, tickers)
                    if missing and cached_panel is not None and not panel_missing_tickers(cached_panel, tickers):
                        return cached_panel, cached_provenance or "asset-cache-unknown"
                    if cache_path is not None and not missing:
                        write_panel_cache_if_complete(cache_path, panel, tickers, "asset-yfinance")
                    return panel, "asset-yfinance" + ("-partial" if missing else "")
        except Exception:
            pass

    if cached_panel is not None:
        return cached_panel, cached_provenance or "asset-cache-unknown"

    # Offline fallback: deterministic geometric random walks on business days.
    dates = pd.bdate_range(start, end)
    rows = []
    for ticker in tickers:
        seed = int(hashlib.sha256(ticker.encode()).hexdigest()[:8], 16)
        rng = np.random.default_rng(seed)
        vol = 0.018 if "-USD" in ticker else 0.010
        drift = 0.00035 if "-USD" in ticker else 0.00020
        ret = rng.normal(drift, vol, len(dates))
        close = 100.0 * np.exp(np.cumsum(ret))
        open_ = close * np.exp(rng.normal(0.0, 0.001, len(dates)))
        spread = np.abs(rng.normal(0.004, 0.001, len(dates)))
        rows.append(
            pd.DataFrame(
                {
                    "date": dates,
                    "ticker": ticker,
                    "open": open_,
                    "high": np.maximum(open_, close) * (1 + spread),
                    "low": np.minimum(open_, close) * (1 - spread),
                    "close": close,
                    "volume": rng.integers(100_000, 5_000_000, len(dates)).astype(float),
                }
            )
        )
    panel = pd.concat(rows, ignore_index=True)
    if cache_path is not None:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        panel.to_parquet(cache_path, index=False)
        Path(str(cache_path) + ".meta.json").write_text(
            json.dumps({"provenance": "asset-deterministic-fallback"}, sort_keys=True), encoding="utf-8"
        )
    return panel, "asset-deterministic-fallback"


def flat_preinception_fill(series: pd.Series) -> pd.Series:
    """Fill pre-inception slots flat while filling later gaps only causally."""
    first = series.first_valid_index()
    if first is None:
        return series
    out = series.ffill()
    out.loc[:first] = series.loc[first]
    return out


def market_data_for_index(panel: pd.DataFrame, tickers: list[str] | tuple[str, ...], index: pd.DatetimeIndex) -> dict[str, pd.DataFrame]:
    """Align a long OHLCV panel to the exact signal calendar and column order."""
    tickers = [str(t).upper() for t in tickers]
    data: dict[str, pd.DataFrame] = {}
    raw_close = panel.pivot(index="date", columns="ticker", values="close").sort_index().reindex(columns=tickers)
    raw_close.index = pd.to_datetime(raw_close.index).tz_localize(None)
    raw_close = raw_close.reindex(index)
    data["tradable"] = raw_close.notna().astype(float)
    for field in OHLCV_COLUMNS:
        wide = panel.pivot(index="date", columns="ticker", values=field).sort_index()
        wide = wide.reindex(columns=tickers)
        wide.index = pd.to_datetime(wide.index).tz_localize(None)
        wide = wide.reindex(index)
        if field == "volume":
            wide = wide.fillna(0.0)
        else:
            # Match Session 1's execution panel: late-listed assets have flat
            # pre-inception placeholders for valuation, while `tradable` remains
            # false there; post-inception gaps are filled only from prior rows.
            wide = wide.apply(flat_preinception_fill, axis=0)
        data[field] = wide.astype(float)
    return data


def prices_from_panel(panel: pd.DataFrame) -> pd.DataFrame:
    prices = panel.pivot(index="date", columns="ticker", values="close").sort_index()
    return prices.ffill().dropna(how="any")


def returns_from_panel(panel: pd.DataFrame) -> pd.DataFrame:
    return prices_from_panel(panel).pct_change(fill_method=None).dropna(how="any")


def ohlcv_for_asset(panel: pd.DataFrame, ticker: str) -> pd.DataFrame:
    part = panel[panel["ticker"] == ticker].set_index("date").sort_index()
    return part[list(OHLCV_COLUMNS)].astype(float)
