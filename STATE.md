# Loopagent State

## Current best metrics

- Best experiment: `v1-trial-028` — exploit best trial v1-trial-026 with Gaussian neighborhood mutation
- IS Sharpe: 1.133
- Validation Sharpe: 1.639
- Validation MaxDD: -5.91%
- Validation annual one-way turnover: 22.53x
- Trials completed in Session 1 vector loop: 29
- Last commit hash: `4d5f7d2`
- Active branch: `session-1-autoresearch-vector`

## Active bottlenecks

- unknown rejection (15x)
- validation Sharpe 1.523 did not improve incumbent 1.584 (1x)
- validation Sharpe 1.536 did not improve incumbent 1.625 (1x)
- validation Sharpe 1.558 did not improve incumbent 1.565 (1x)
- validation Sharpe 1.558 did not improve incumbent 1.630 (1x)
- Validation sample is short; parameter-neighbor instability and turnover are the main rejection causes.
- Carry is only a total-return/volatility proxy because no financing, yield, or term-structure feed is in scope.

## Next 5 untested hypotheses

1. exploit best trial v1-trial-028 with Gaussian neighborhood mutation
2. exploit best trial v1-trial-028 with Gaussian neighborhood mutation
3. exploit best trial v1-trial-028 with Gaussian neighborhood mutation
4. exploit best trial v1-trial-028 with Gaussian neighborhood mutation
5. exploit best trial v1-trial-028 with Gaussian neighborhood mutation

## Self-review checkpoint

No checkpoint reached yet.

## Locked holdout control

`2024-12-01` through `2026-12-01` remains locked until the final commit. No iteration may train, select, or validate on it.
