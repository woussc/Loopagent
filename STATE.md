# Loopagent State

## Current best metrics

- Best experiment: `v1-trial-016` — corrective re-execution of v1-trial-012 after keep-gate harness fix: explore mutated weekly AVWAP trend blend
- IS Sharpe: 0.985
- Validation Sharpe: 1.340
- Validation MaxDD: -8.96%
- Validation annual one-way turnover: 25.51x
- Trials completed in Session 1 vector loop: 16
- Last commit hash: `69a361d`
- Active branch: `session-1-autoresearch-vector`

## Active bottlenecks

- unknown rejection (15x)
- Validation sample is short; parameter-neighbor instability and turnover are the main rejection causes.
- Carry is only a total-return/volatility proxy because no financing, yield, or term-structure feed is in scope.

## Next 5 untested hypotheses

1. exploit best trial v1-trial-016 with Gaussian neighborhood mutation
2. exploit best trial v1-trial-016 with Gaussian neighborhood mutation
3. exploit best trial v1-trial-016 with Gaussian neighborhood mutation
4. exploit best trial v1-trial-016 with Gaussian neighborhood mutation
5. exploit best trial v1-trial-016 with Gaussian neighborhood mutation

## Self-review checkpoint

Corrective checkpoint: re-established v1-trial-012 as incumbent after fixing the empty-reason keep-gate harness bug; erroneous discard rows were preserved append-only.

## Locked holdout control

`2024-12-01` through `2026-12-01` remains locked until the final commit. No iteration may train, select, or validate on it.
