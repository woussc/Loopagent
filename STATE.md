# Loopagent State

## Current best metrics

- Best experiment: `v1-trial-017` — exploit best trial v1-trial-016 with Gaussian neighborhood mutation
- IS Sharpe: 1.038
- Validation Sharpe: 1.417
- Validation MaxDD: -7.45%
- Validation annual one-way turnover: 25.75x
- Trials completed in Session 1 vector loop: 17
- Last commit hash: `2bf91d9`
- Active branch: `session-1-autoresearch-vector`

## Active bottlenecks

- unknown rejection (15x)
- Validation sample is short; parameter-neighbor instability and turnover are the main rejection causes.
- Carry is only a total-return/volatility proxy because no financing, yield, or term-structure feed is in scope.

## Next 5 untested hypotheses

1. exploit best trial v1-trial-017 with Gaussian neighborhood mutation
2. exploit best trial v1-trial-017 with Gaussian neighborhood mutation
3. exploit best trial v1-trial-017 with Gaussian neighborhood mutation
4. exploit best trial v1-trial-017 with Gaussian neighborhood mutation
5. exploit best trial v1-trial-017 with Gaussian neighborhood mutation

## Self-review checkpoint

No checkpoint reached yet.

## Locked holdout control

`2024-12-01` through `2026-12-01` remains locked until the final commit. No iteration may train, select, or validate on it.
