# Loopagent State

## Current state

- Repository baseline inspected at `origin/main` commit `df734b5` before session work.
- `signals_v1.parquet`: not present yet; auditor discovery adapter enabled.
- `ml_signals_v2.parquet`: not present yet; auditor discovery adapter enabled.
- `EXPERIMENTS.jsonl`: initialized with the bootstrap row; multiple-testing count defaults to observed rows when populated.
- Active branch target: `session-2-qlib-rd-loop`.
- Current objective: autonomous Qlib/RD-Agent-style factor-mining loop under `02_qlib_rd_loop/`.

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

No audit has completed yet.

## Status log

- 2026-12-15: Session 2 bootstrapped after reconciling the pre-existing governance baseline.
