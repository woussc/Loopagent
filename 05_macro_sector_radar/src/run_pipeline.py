"""Unified CLI orchestrator for Loopagent 05_macro_sector_radar.

Usage:
  python -m src.run_pipeline
  python -m src.run_pipeline --focus NVDA,JPM,CEG --dry-run
"""
from __future__ import annotations

import argparse
from pathlib import Path
from typing import List

import pandas as pd
import yaml

from .edgar_bank import parse_bank_tickers
from .edgar_corporate import parse_corporate_tickers
from .email_briefing import render_markdown_briefing
from .macro_ingest import build_macro_snapshot, load_prior_snapshot, save_macro_snapshot
from .macro_stress import run_contemporaneous_stress

MODULE_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG = MODULE_ROOT / "config" / "watchlist.yaml"
DATA_DIR = MODULE_ROOT / "data"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run Loopagent Macro & Sector Radar pipeline.")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG, help="Path to watchlist.yaml")
    parser.add_argument(
        "--focus",
        type=str,
        default="",
        help="Comma-separated ad-hoc focus tickers (e.g. 'NVDA,JPM,VST').",
    )
    parser.add_argument(
        "--focus-only",
        action="store_true",
        help="When --focus is set, run EDGAR fundamentals & stress tests ONLY on focus tickers.",
    )
    parser.add_argument("--skip-edgar", action="store_true", help="Skip SEC EDGAR parsing (macro + stress only).")
    parser.add_argument("--dry-run", action="store_true", help="Do not overwrite data/ snapshots.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    cfg = yaml.safe_load(args.config.read_text(encoding="utf-8"))

    focus_tickers: List[str] = [
        t.strip().upper() for t in args.focus.split(",") if t.strip()
    ]

    prior_path = DATA_DIR / "latest_macro_snapshot.json"
    prior_snap = load_prior_snapshot(prior_path)

    # 1. Macro ingest + threshold breaches
    snap, raw_macro = build_macro_snapshot(
        macro_cfg=cfg["macro_series"],
        thresholds=cfg["thresholds"],
        prior_snapshot=prior_snap,
    )

    # 2. Contemporaneous stress-test universe (Decision 5: NO lagging)
    stress_universe = list(cfg.get("stress_etf_proxies", []))
    if focus_tickers:
        stress_universe = focus_tickers if args.focus_only else list(dict.fromkeys(stress_universe + focus_tickers))
    stress_df = run_contemporaneous_stress(
        tickers=stress_universe,
        raw_macro=raw_macro,
        stress_shocks=cfg["stress_shocks"],
    )

    # 3. Sector EDGAR fundamentals (split Bank vs Corporate schemas)
    bank_tickers_cfg = set(cfg["sectors"]["ai_financials_banks"]["tickers"])
    corp_tickers_cfg = (
        list(cfg["sectors"]["ai_energy_grid"]["tickers"])
        + list(cfg["sectors"]["ai_biopharma"]["tickers"])
    )

    if args.focus_only and focus_tickers:
        bank_list = [t for t in focus_tickers if t in bank_tickers_cfg]
        corp_list = [t for t in focus_tickers if t not in bank_tickers_cfg]
    else:
        bank_list = list(bank_tickers_cfg)
        corp_list = list(dict.fromkeys(corp_tickers_cfg + [t for t in focus_tickers if t not in bank_tickers_cfg]))

    bank_df = pd.DataFrame()
    corp_df = pd.DataFrame()
    if not args.skip_edgar:
        if bank_list:
            bank_df = parse_bank_tickers(bank_list)
        if corp_list:
            corp_df = parse_corporate_tickers(corp_list)

    # 4. Render Markdown briefing
    briefing_md = render_markdown_briefing(
        snap=snap,
        stress_df=stress_df,
        bank_df=bank_df,
        corp_df=corp_df,
        focus_tickers=focus_tickers or None,
    )

    # 5. Persist versioned snapshots to data/ (committed by GitHub Actions)
    if not args.dry_run:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        save_macro_snapshot(snap, prior_path)
        stress_df.to_csv(DATA_DIR / "latest_stress_matrix.csv", index=False)
        if not bank_df.empty:
            bank_df.to_csv(DATA_DIR / "latest_bank_xbrl.csv", index=False)
        if not corp_df.empty:
            corp_df.to_csv(DATA_DIR / "latest_corporate_xbrl.csv", index=False)
        (DATA_DIR / "latest_briefing.md").write_text(briefing_md, encoding="utf-8")

        # Export aligned daily macro factors for Modules 01-02 (closes STATE.md carry/credit gap)
        macro_df = pd.DataFrame(raw_macro).sort_index().ffill()
        if "US10Y" in macro_df.columns and "US2Y" in macro_df.columns:
            macro_df["SPREAD_2S10S_BPS"] = (macro_df["US10Y"] - macro_df["US2Y"]) * 100.0
        macro_df.index.name = "date"
        macro_df.to_csv(DATA_DIR / "macro_factors.csv")

    print(briefing_md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
