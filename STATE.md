# Loopagent State

## Current state

- Branch: `session-2-qlib-rd-loop`.
- Qlib dataset: 30 liquid US ETFs + 30 large-cap liquid equities, adjusted daily OHLCV, 2015-01-02 through 2026-12-01.
- `ml_signals_v2.parquet`: present in `02_qlib_rd_loop/results/`.
- `EXPERIMENTS.jsonl`: audit-preserving trial ledger; invalidated entries are retained and corrections are appended.

## Active quality gates

- Future-mutation leakage red-team: required pass.
- Deflated Sharpe Ratio: `DSR >= 0.95` (independent auditor stage).
- Probability of Backtest Overfitting: `PBO <= 0.30` (independent auditor stage).
- Out-of-sample retention: `OOS Sharpe >= 50% of IS Sharpe` (independent auditor stage).

## Temporal governance

- Train: 2015-01-01 through 2021-12-31.
- Validation: 2022-01-01 through 2024-11-30, with the final two label-horizon sessions purged when evaluating or fitting against locked holdout.
- Locked holdout: 2024-12-01 through 2026-12-01; the original flawed run is invalidated and one user-authorized corrected superseding evaluation is frozen.
- No forward filling or negative-lag factor references are permitted.

## Autonomous R&D progress

- Completed rounds: 5 / 5.
- Trials completed: 50 / 50.
- Kept factors: 0.
- Latest round: 5 kept=0 rejected=10.

## Locked holdout

- Corrected locked holdout evaluation has been executed and frozen; the original flawed evaluation is marked invalidated in `EXPERIMENTS.jsonl`.
- Net annualized return: 0.12584986220470418
- Net Sharpe: 0.6210519375191417

## Latest auditor diagnosis

Independent auditor has not run yet.
