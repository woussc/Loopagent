"""Regression tests for autonomous loop orchestration helpers."""

from __future__ import annotations

import json
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from data_adapter import ETF_UNIVERSE, ArtifactDiscovery, clear_materialized_artifacts, download_asset_ohlcv, download_public_etf_ohlcv, latest_session1_signal, load_signal_parquet, market_data_for_index, trusted_artifact_ref
from loop_runner import build_gatekeeper_command, extract_json_payload
from upstream_audit import reviewed_candidate_spec, validate_upstream_market_data
from gatekeeper_cli import invalid_overfit_decision, signal_adapter_errors, strategy_gate_approved, write_report


def artifact_with_epoch(path: Path, epoch: int) -> Path:
    path.write_bytes(b"artifact")
    Path(str(path) + ".meta.json").write_text(json.dumps({"committed_at": epoch}), encoding="utf-8")
    return path


def test_latest_session1_signal_prefers_newer_superseding_v2(tmp_path: Path) -> None:
    v1 = artifact_with_epoch(tmp_path / "signals_v1.parquet", 100)
    v2 = artifact_with_epoch(tmp_path / "signals_v2.parquet", 200)
    discovery = ArtifactDiscovery(root=tmp_path, signals_v1=v1, signals_v2=v2, ml_signals_v2=None, experiments=None)
    assert latest_session1_signal(discovery) == v2


def test_long_signal_adapter_prefers_ml_ensemble_column(tmp_path: Path) -> None:
    path = tmp_path / "ml_signals_v2.parquet"
    pd.DataFrame(
        {
            "datetime": pd.to_datetime(["2024-01-02", "2024-01-02", "2024-01-03", "2024-01-03"]),
            "instrument": ["SPY", "QQQ", "SPY", "QQQ"],
            "ridge": [9.0, 9.0, 9.0, 9.0],
            "ensemble": [0.1, -0.2, 0.3, 0.4],
        }
    ).set_index("datetime").to_parquet(path)
    wide, meta = load_signal_parquet(path)
    assert meta["rows"] == "2"
    assert abs(wide.loc[pd.Timestamp("2024-01-02"), "SPY"] - 0.1) < 1e-12
    assert abs(wide.loc[pd.Timestamp("2024-01-03"), "QQQ"] - 0.4) < 1e-12


def test_loop_runner_recovers_final_json_payload() -> None:
    payload, error = extract_json_payload('warning text\n{\n  "status": "rejected",\n  "approved_count": 0\n}\n')
    assert error is None
    assert payload == {"status": "rejected", "approved_count": 0}


def test_untrusted_sibling_branch_cannot_supply_session_evidence() -> None:
    assert trusted_artifact_ref("origin/session-1-autoresearch-vector", "01_autoresearch_vector/results/signals_v1.parquet")
    assert trusted_artifact_ref("origin/session-2-qlib-rd-loop", "02_qlib_rd_loop/results/ml_signals_v2.parquet")
    assert not trusted_artifact_ref("origin/session-4-nautilus-orchestrator", "01_autoresearch_vector/results/signals_v1.parquet")
    assert not trusted_artifact_ref("origin/evil-branch", "EXPERIMENTS.jsonl")


def test_materialization_cleanup_preserves_price_cache(tmp_path: Path) -> None:
    price_cache = tmp_path / "asset_ohlcv_cached.parquet"
    price_cache.write_bytes(b"prices")
    price_meta = tmp_path / "asset_ohlcv_cached.parquet.meta.json"
    price_meta.write_text('{"provenance":"asset-yfinance"}', encoding="utf-8")
    stale_dir = tmp_path / "session-1-autoresearch-vector"
    stale_dir.mkdir()
    (stale_dir / "signals_v1.parquet").write_bytes(b"stale")
    clear_materialized_artifacts(tmp_path)
    assert price_cache.read_bytes() == b"prices"
    assert price_meta.exists()
    assert not stale_dir.exists()


def test_superseding_v2_wins_even_without_commit_metadata(tmp_path: Path) -> None:
    v1 = artifact_with_epoch(tmp_path / "signals_v1.parquet", 999999999)
    v2 = tmp_path / "signals_v2.parquet"
    v2.write_bytes(b"artifact")
    discovery = ArtifactDiscovery(root=tmp_path, signals_v1=v1, signals_v2=v2, ml_signals_v2=None, experiments=None)
    assert latest_session1_signal(discovery) == v2


def test_reviewed_candidate_fixture_is_selected_by_signal_artifact_version() -> None:
    v1_fixture, v1_hash = reviewed_candidate_spec("signals_v1.parquet")
    v2_fixture, v2_hash = reviewed_candidate_spec("signals_v2.parquet")
    assert v1_fixture.name == "session1_strategy_candidate_v1.py"
    assert v2_fixture.name == "session1_strategy_candidate_v2.py"
    assert v1_hash != v2_hash


def test_loop_runner_forwards_exactly_one_selected_root() -> None:
    root = Path("/tmp/audited-checkout")
    cmd = build_gatekeeper_command(root, ["--audit-only"])
    assert cmd.count("--root") == 1
    assert str(root) in cmd
    assert cmd[-1] == "--audit-only"


def test_online_run_replaces_synthetic_asset_cache(tmp_path: Path, monkeypatch) -> None:
    synthetic, synthetic_provenance = download_asset_ohlcv(["AAA"], "2024-01-01", "2024-01-10", cache_dir=tmp_path, allow_network=False)
    assert synthetic_provenance == "asset-deterministic-fallback"

    import yfinance as yf

    dates = pd.bdate_range("2024-01-01", "2024-01-09")
    fields = ["Open", "High", "Low", "Close", "Volume"]
    columns = pd.MultiIndex.from_product([fields, ["AAA"]])
    raw = pd.DataFrame(100.0, index=dates, columns=columns)
    raw[("Volume", "AAA")] = 1000.0
    monkeypatch.setattr(yf, "download", lambda *args, **kwargs: raw)

    real, real_provenance = download_asset_ohlcv(["AAA"], "2024-01-01", "2024-01-10", cache_dir=tmp_path, allow_network=True)
    assert real_provenance == "asset-yfinance"
    assert len(real) == len(dates)
    assert np.allclose(real["close"], 100.0)
    assert not real["close"].equals(synthetic["close"]) or len(real) != len(synthetic)


def test_market_data_flat_fills_preinception_but_marks_untradable() -> None:
    dates = pd.bdate_range("2024-01-01", periods=5)
    rows = []
    for i, date in enumerate(dates):
        rows.append({"date": date, "ticker": "BBB", "open": 20.0, "high": 21.0, "low": 19.0, "close": 20.0 + i, "volume": 1000.0})
    for i in [2, 4]:
        rows.append({"date": dates[i], "ticker": "AAA", "open": 10.0, "high": 11.0, "low": 9.0, "close": 10.0 + i, "volume": 500.0})
    panel = pd.DataFrame(rows)
    data = market_data_for_index(panel, ["AAA", "BBB"], pd.DatetimeIndex(dates))
    assert data["close"].loc[dates[0], "AAA"] == 12.0
    assert data["tradable"].loc[dates[0], "AAA"] == 0.0
    assert data["tradable"].loc[dates[2], "AAA"] == 1.0
    assert data["close"].loc[dates[3], "AAA"] == 12.0
    assert data["tradable"].loc[dates[3], "AAA"] == 0.0


def test_online_public_etf_run_replaces_synthetic_cache(tmp_path: Path, monkeypatch) -> None:
    _synthetic, synthetic_provenance = download_public_etf_ohlcv("2024-01-01", "2024-01-10", cache_dir=tmp_path, allow_network=False)
    assert synthetic_provenance == "deterministic-etf-like-fallback"

    import yfinance as yf

    dates = pd.bdate_range("2024-01-01", "2024-01-09")
    fields = ["Open", "High", "Low", "Close", "Volume"]
    columns = pd.MultiIndex.from_product([fields, list(ETF_UNIVERSE)])
    raw = pd.DataFrame(100.0, index=dates, columns=columns)
    for ticker in ETF_UNIVERSE:
        raw[("Volume", ticker)] = 1000.0
    monkeypatch.setattr(yf, "download", lambda *args, **kwargs: raw)

    real, real_provenance = download_public_etf_ohlcv("2024-01-01", "2024-01-10", cache_dir=tmp_path, allow_network=True)
    assert real_provenance == "public-etf-yfinance"
    assert set(real["ticker"]) == set(ETF_UNIVERSE)
    assert np.allclose(real["close"], 100.0)


def test_signal_adapter_errors_are_fail_closed_evidence() -> None:
    errors = signal_adapter_errors(
        {"signal_adapters": [{"label": "ml_signals_v2", "status": "adapter_error", "error": "bad parquet"}, {"label": "signals_v1", "status": "loaded"}]}
    )
    assert errors == {"ml_signals_v2": "bad parquet"}


def test_track_errors_block_strategy_approval() -> None:
    audit = SimpleNamespace(passed=True)
    overfit = SimpleNamespace(passed=True)
    assert not strategy_gate_approved(audit, overfit, {"passed": True}, {"artifact_ingestion": "bad parquet"})
    assert strategy_gate_approved(audit, overfit, {"passed": True}, {})


def test_partial_download_does_not_overwrite_complete_asset_cache(tmp_path: Path, monkeypatch) -> None:
    import yfinance as yf

    dates = pd.bdate_range("2024-01-01", "2024-01-09")

    def frame_for(tickers):
        fields = ["Open", "High", "Low", "Close", "Volume"]
        columns = pd.MultiIndex.from_product([fields, list(tickers)])
        raw = pd.DataFrame(100.0, index=dates, columns=columns)
        for ticker in tickers:
            raw[("Volume", ticker)] = 1000.0
        return raw

    monkeypatch.setattr(yf, "download", lambda *args, **kwargs: frame_for(["AAA", "BBB"]))
    _panel, provenance = download_asset_ohlcv(["AAA", "BBB"], "2024-01-01", "2024-01-10", cache_dir=tmp_path, allow_network=True)
    assert provenance == "asset-yfinance"
    cache_file = next(tmp_path.glob("asset_ohlcv_*.parquet"))
    assert set(pd.read_parquet(cache_file)["ticker"]) == {"AAA", "BBB"}

    monkeypatch.setattr(yf, "download", lambda *args, **kwargs: frame_for(["AAA"]))
    # Drop the metadata sidecar so the online path is forced to refresh the legacy cache.
    Path(str(cache_file) + ".meta.json").unlink()
    panel, refreshed_provenance = download_asset_ohlcv(["AAA", "BBB"], "2024-01-01", "2024-01-10", cache_dir=tmp_path, allow_network=True)
    assert refreshed_provenance == "asset-yfinance-partial"
    assert set(panel["ticker"]) == {"AAA"}
    assert set(pd.read_parquet(cache_file)["ticker"]) == {"AAA", "BBB"}


def test_partial_real_download_preferred_over_complete_synthetic_cache(tmp_path: Path, monkeypatch) -> None:
    import yfinance as yf

    synthetic, synthetic_provenance = download_asset_ohlcv(["AAA", "BBB"], "2024-01-01", "2024-01-10", cache_dir=tmp_path, allow_network=False)
    assert synthetic_provenance == "asset-deterministic-fallback"
    assert set(synthetic["ticker"]) == {"AAA", "BBB"}
    cache_file = next(tmp_path.glob("asset_ohlcv_*.parquet"))

    dates = pd.bdate_range("2024-01-01", "2024-01-09")
    fields = ["Open", "High", "Low", "Close", "Volume"]
    columns = pd.MultiIndex.from_product([fields, ["AAA"]])
    raw = pd.DataFrame(100.0, index=dates, columns=columns)
    raw[("Volume", "AAA")] = 1000.0
    monkeypatch.setattr(yf, "download", lambda *args, **kwargs: raw)

    panel, provenance = download_asset_ohlcv(["AAA", "BBB"], "2024-01-01", "2024-01-10", cache_dir=tmp_path, allow_network=True)
    assert provenance == "asset-yfinance-partial"
    assert set(panel["ticker"]) == {"AAA"}
    cached = pd.read_parquet(cache_file)
    assert set(cached["ticker"]) == {"AAA", "BBB"}


def test_upstream_market_data_validation_rejects_partial_or_synthetic() -> None:
    panel = pd.DataFrame({"ticker": ["AAA"], "close": [100.0]})
    try:
        validate_upstream_market_data(panel, ["AAA", "BBB"], "asset-yfinance-partial")
    except ValueError as exc:
        assert "BBB" in str(exc)
    else:
        raise AssertionError("partial upstream market data must fail closed")

    complete = pd.DataFrame({"ticker": ["AAA", "BBB"], "close": [100.0, 100.0]})
    try:
        validate_upstream_market_data(complete, ["AAA", "BBB"], "asset-deterministic-fallback")
    except ValueError as exc:
        assert "untrusted market-data provenance" in str(exc)
    else:
        raise AssertionError("synthetic upstream market data must fail closed")

    validate_upstream_market_data(complete, ["AAA", "BBB"], "asset-yfinance")


def test_invalid_overfit_report_suppresses_placeholder_metrics(tmp_path: Path) -> None:
    overfit = invalid_overfit_decision(41, "missing authenticated OHLCV for BBB")
    report = tmp_path / "report.md"
    write_report(report, {}, {"passed": True}, overfit, {}, {}, [])
    text = report.read_text(encoding="utf-8")
    assert "Multiple-testing gate: **ERROR**" in text
    assert "placeholder scores are suppressed" in text
    assert "Deflated Sharpe Ratio" not in text
    assert overfit.valid is False
