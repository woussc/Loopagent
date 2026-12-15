# Loopagent State

## Current best metrics

- No surviving strategy yet.
- Trials completed in Session 1 vector loop: 0
- Last commit hash: `df734b5`
- Active branch: `session-1-autoresearch-vector`

## Active bottlenecks

- none yet
- Validation sample is short; parameter-neighbor instability and turnover are the main rejection causes.
- Carry is only a total-return/volatility proxy because no financing, yield, or term-structure feed is in scope.

## Next 5 untested hypotheses

1. baseline momentum/trend/AVWAP blend
2. cross-sectional momentum core
3. weekly AVWAP trend blend
4. vol-targeted carry proxy
5. short-term mean reversion overlay

## Self-review checkpoint

Session 1 spine initialized; no checkpoint reached yet.

## Locked holdout control

`2024-12-01` through `2026-12-01` remains locked until the final commit. No iteration may train, select, or validate on it.
