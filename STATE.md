# Loopagent State

## Current state

- Repository initialized before upstream session artifacts were available on `main`.
- `signals_v1.parquet`: not present yet; auditor discovery adapter enabled.
- `ml_signals_v2.parquet`: not present yet; auditor discovery adapter enabled.
- `EXPERIMENTS.jsonl`: initialized empty; multiple-testing count defaults to observed rows when populated.

## Active quality gates

- Future-mutation leakage red-team: required pass.
- Deflated Sharpe Ratio: `DSR >= 0.95`.
- Probability of Backtest Overfitting: `PBO <= 0.30`.
- Out-of-sample retention: `OOS Sharpe >= 50% of IS Sharpe`.

## Latest auditor diagnosis

- Last run: `2026-12-15T16:27:17Z`
- Track A leakage red-team: `PASS`
- Track B overfit gate: `FAIL`; DSR `0.954`, PBO `0.929`, retention `115.9%`, N_trials `0`
- Track C allocator loop: approved `none`; rejected `inverse_volatility, distributionally_robust_cvar, hierarchical_risk_parity, nested_clusters_cvar`
- Data provenance: `public-etf-cache`

### Root-cause feedback for future loops
- Overfit gate rejection: PBO 0.929 above 0.300 across CPCV paths
- `inverse_volatility`: crisis regime weakness: 2020 Sharpe 2.04, 2022 Sharpe -2.17
- `distributionally_robust_cvar`: crisis regime weakness: 2020 Sharpe 0.76, 2022 Sharpe -1.75
- `hierarchical_risk_parity`: passed allocator stress/tail diagnostics
- `nested_clusters_cvar`: passed allocator stress/tail diagnostics

## Operational instructions for future loops

- Do not increase signal complexity when DSR/PBO fail; first reduce effective trial count and freeze validation splits.
- Treat future-mutation leakage tests as a hard stop: no optimization or allocator experiment counts as evidence while they fail.
- Reuse this auditor's exact CPCV purging/embargo settings before changing Session 1 or Session 2 hypotheses.
