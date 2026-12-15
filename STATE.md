# Loopagent State

## Current best metrics

- No surviving strategy yet.
- Trials completed in Session 1 vector loop: 12
- Last commit hash: `c462a06`
- Active branch: `session-1-autoresearch-vector`

## Active bottlenecks

- unknown rejection (12x)
- Validation sample is short; parameter-neighbor instability and turnover are the main rejection causes.
- Carry is only a total-return/volatility proxy because no financing, yield, or term-structure feed is in scope.

## Next 5 untested hypotheses

1. explore mutated vol-targeted carry proxy
2. explore mutated short-term mean reversion overlay
3. explore mutated regime-filtered momentum
4. explore mutated cross-sectional momentum core
5. explore mutated weekly AVWAP trend blend

## Self-review checkpoint

No checkpoint reached yet.

## Locked holdout control

`2024-12-01` through `2026-12-01` remains locked until the final commit. No iteration may train, select, or validate on it.
