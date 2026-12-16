# Loopagent State

## Current state

- Repository baseline inspected at `origin/main` commit `df734b5` before session work.
- `signals_v1.parquet`: present on `origin/session-1-autoresearch-vector` under `01_autoresearch_vector/results/`; not yet merged into `main`, so the auditor materializes it directly from that branch ref.
- `ml_signals_v2.parquet`: not present yet; auditor discovery adapter enabled.
- `EXPERIMENTS.jsonl`: initialized with the bootstrap row on `main`; richer cumulative trial history exists on `origin/session-1-autoresearch-vector` and is preferred by the auditor when available.
- Active branch target: `session-2-qlib-rd-loop` for upstream ML iteration; `session-3-auditor-skfolio` owns this auditor diagnosis.

## Active quality gates

- Future-mutation leakage red-team: required pass.
- Deflated Sharpe Ratio: `DSR >= 0.95`.
- Probability of Backtest Overfitting: `PBO <= 0.30`.
- Out-of-sample retention: `OOS Sharpe >= 50% of IS Sharpe`.

## Temporal governance

- Train: 2015-01-01 through 2021-12-31.
- Validation: 2022-01-01 through 2024-11-30.
- Locked holdout: 2024-12-01 through 2026-12-01; evaluate once only after model selection is frozen.

## Latest auditor diagnosis

- Last run: `2026-12-16T00:40:39Z`
- Track A leakage red-team: `PASS`
- Track B overfit gate: `FAIL`; DSR `0.914`, PBO `0.286`, retention `-37.1%`, N_trials `41`
- Track C allocator loop: globally approved `none`; clean allocator diagnostics `hierarchical_risk_parity, nested_clusters_cvar`; flagged `inverse_volatility, distributionally_robust_cvar`
- Data provenance: `asset-yfinance`

### Root-cause feedback for future loops
- Overfit gate rejection: DSR 0.914 below 0.950 after exact cumulative N_trials=41
- Overfit gate rejection: locked-holdout Sharpe retention -37.1% below 50% (selection-window Sharpe 1.11, locked holdout -0.41)
- `inverse_volatility`: crisis regime weakness: 2020 Sharpe 1.95, 2022 Sharpe -2.19
- `distributionally_robust_cvar`: crisis regime weakness: 2020 Sharpe 0.66, 2022 Sharpe -1.78
- `hierarchical_risk_parity`: passed allocator stress/tail diagnostics
- `nested_clusters_cvar`: passed allocator stress/tail diagnostics

## Operational instructions for future loops

- Do not increase signal complexity when any overfit gate fails; first reduce effective trial count and freeze validation splits.
- Treat future-mutation leakage tests as a hard stop: no optimization or allocator experiment counts as evidence while they fail.
- Reuse this auditor's exact CPCV purging/embargo settings before changing Session 1 or Session 2 hypotheses.
