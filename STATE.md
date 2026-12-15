# Loopagent State

## Current best metrics

- Best experiment: `v1-trial-019` — exploit best trial v1-trial-018 with Gaussian neighborhood mutation
- IS Sharpe: 1.146
- Validation Sharpe: 1.565
- Validation MaxDD: -5.47%
- Validation annual one-way turnover: 20.04x
- Trials completed in Session 1 vector loop: 20
- Last commit hash: `a56cf5d`
- Active branch: `session-1-autoresearch-vector`

## Active bottlenecks

- unknown rejection (15x)
- validation Sharpe 1.558 did not improve incumbent 1.565 (1x)
- Validation sample is short; parameter-neighbor instability and turnover are the main rejection causes.
- Carry is only a total-return/volatility proxy because no financing, yield, or term-structure feed is in scope.

## Next 5 untested hypotheses

1. exploit best trial v1-trial-019 with Gaussian neighborhood mutation
2. exploit best trial v1-trial-019 with Gaussian neighborhood mutation
3. exploit best trial v1-trial-019 with Gaussian neighborhood mutation
4. exploit best trial v1-trial-019 with Gaussian neighborhood mutation
5. exploit best trial v1-trial-019 with Gaussian neighborhood mutation

## Self-review checkpoint

Checkpoint after 20 trials: 4 kept; dominant failures: unknown rejection (15x); validation Sharpe 1.558 did not improve incumbent 1.565 (1x).

## Locked holdout control

`2024-12-01` through `2026-12-01` remains locked until the final commit. No iteration may train, select, or validate on it.
