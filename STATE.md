# Loopagent State

## Current state

- Branch: `session-2-qlib-rd-loop`.
- Qlib dataset: 30 liquid US ETFs + 30 large-cap liquid equities, adjusted daily OHLCV, 2015-01-02 through 2026-12-01.
- `ml_signals_v2.parquet`: present in `02_qlib_rd_loop/results/`.
- `EXPERIMENTS.jsonl`: append-only trial ledger; rejected and kept trials are both retained.

## Active quality gates

- Future-mutation leakage red-team: required pass.
- Deflated Sharpe Ratio: `DSR >= 0.95` (independent auditor stage).
- Probability of Backtest Overfitting: `PBO <= 0.30` (independent auditor stage).
- Out-of-sample retention: `OOS Sharpe >= 50% of IS Sharpe` (independent auditor stage).

## Temporal governance

- Train: 2015-01-01 through 2021-12-31.
- Validation: 2022-01-01 through 2024-11-30.
- Locked holdout: 2024-12-01 through 2026-12-01; evaluate once only after model selection is frozen.
- No forward filling or negative-lag factor references are permitted.

## Autonomous R&D progress

- Completed rounds: 5 / 5.
- Trials completed: 50 / 50.
- Kept factors: 0.
- Latest round: 5 kept=0 rejected=10.

## Locked holdout

- Locked holdout evaluation has been executed once and frozen.
- Net annualized return: 0.11143807504470438
- Net Sharpe: 0.5569963007445051

## Latest auditor diagnosis

Independent auditor has not run yet.
