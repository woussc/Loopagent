"""Hard-stop CI schema and no-lagging guards for 05_macro_sector_radar."""
from __future__ import annotations

import inspect
from pathlib import Path

import yaml

from src import macro_stress
from src.macro_ingest import MacroSnapshot
from src.email_briefing import render_markdown_briefing
import pandas as pd

MODULE_ROOT = Path(__file__).resolve().parent.parent


def test_watchlist_config_schema():
    cfg = yaml.safe_load((MODULE_ROOT / "config" / "watchlist.yaml").read_text(encoding="utf-8"))
    assert "thresholds" in cfg
    assert "macro_series" in cfg
    assert "stress_shocks" in cfg
    assert "sectors" in cfg
    assert cfg["sectors"]["ai_financials_banks"]["parser"] == "bank"
    assert cfg["sectors"]["ai_energy_grid"]["parser"] == "corporate"
    # Review-capacity guardrail: keep default watchlists tight (<= 10 per sector)
    for name, sec in cfg["sectors"].items():
        assert len(sec["tickers"]) <= 10, f"Sector {name} exceeds 10-ticker review cap"


def test_no_lagged_forecasting_in_stress_module():
    """Decision 5 hard guard: macro_stress must remain strictly contemporaneous (no .shift() lag)."""
    source = inspect.getsource(macro_stress)
    assert ".shift(" not in source, "Lagged .shift() detected in macro_stress.py — violates Decision 5!"


def test_briefing_renderer_handles_empty_frames():
    snap = MacroSnapshot(
        as_of_utc="2026-12-20T00:00:00Z",
        series={"US10Y": {"fred_id": "DGS10", "date": "2026-12-18", "value": 4.25, "unit": "pct"}},
        deltas={"US10Y": 18.0},
        breaches=["US10Y move +18.0 bps (>= 15.0 bps)"],
        trigger_fired=True,
    )
    md = render_markdown_briefing(snap, pd.DataFrame(), pd.DataFrame(), pd.DataFrame(), focus_tickers=["JPM"])
    assert "TRIGGER FIRED" in md
    assert "Focus Tickers:** JPM" in md
    assert "US10Y" in md
