# 05_macro_sector_radar (Loopagent Module 05)

Macro, central-bank transmission, and multi-sector fundamental radar designed for `woussc/Loopagent`.

## Architecture & Locked Decisions
- **Repo Home:** `05_macro_sector_radar/` inside `Loopagent` (unlimited free GitHub Actions on public repo).
- **Model Boundary (No Lagging):** Strictly contemporaneous 36-month OLS regime stress-testing (`macro_stress.py`). Enforced by `tests/test_schema_guards.py` (fails CI if `.shift()` is introduced).
- **Split SEC EDGAR Schemas:**
  - `edgar_corporate.py`: Cash, Total Debt, OCF, and runway for Energy/Grid, BioPharma, and ad-hoc non-bank tickers.
  - `edgar_bank.py`: Dedicated bank balance-sheet/income parser (`LDR %`, `Funding Cost %`, `NIM Proxy %`, `NII Share %`, `PCL bps`, `Efficiency %`, `Equity/Assets %`) + hybrid XBRL/10-K text `CET1 %` extractor.
- **Variable Focus Tickers:** Edit `config/watchlist.yaml` for defaults or pass `--focus TICKER1,TICKER2` (or GitHub Actions `workflow_dispatch` input `focus_tickers`) on demand.
- **Output Sink:** Commits versioned snapshots to `05_macro_sector_radar/data/` and emails concise briefings via SMTP.

## Quick Setup in `woussc/Loopagent`
1. Copy `05_macro_sector_radar/` into the root of `Loopagent`.
2. Move `05_macro_sector_radar/.github/workflows/macro_radar.yml` to `.github/workflows/macro_radar.yml` at the repo root.
3. Add these GitHub Repository Secrets (for Gmail SMTP, use a Gmail App Password):
   - `SMTP_HOST` (`smtp.gmail.com`)
   - `SMTP_PORT` (`587`)
   - `SMTP_USER` (your sender email)
   - `SMTP_PASS` (your Gmail App Password)
   - `BRIEFING_TO_EMAIL` (your recipient email)
4. Trigger manually via **Actions -> Macro & Sector Radar -> Run workflow** (optionally enter `focus_tickers` like `NVDA,JPM,CEG`).

## Local CLI Examples
```bash
cd 05_macro_sector_radar
pip install -r requirements.txt
pytest -q
python -m src.run_pipeline --focus NVDA,JPM --focus-only --dry-run
```
