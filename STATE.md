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

No audit has completed yet.
