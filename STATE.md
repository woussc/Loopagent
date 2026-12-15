# Loopagent State

## Current best metrics

- No surviving strategy yet.
- Trials completed in Session 1 vector loop: 10
- Last commit hash: `de59a09`
- Active branch: `session-1-autoresearch-vector`

## Active bottlenecks

- unknown rejection (10x)
- Validation sample is short; parameter-neighbor instability and turnover are the main rejection causes.
- Carry is only a total-return/volatility proxy because no financing, yield, or term-structure feed is in scope.

## Next 5 untested hypotheses

1. explore mutated cross-sectional momentum core
2. explore mutated weekly AVWAP trend blend
3. explore mutated vol-targeted carry proxy
4. explore mutated short-term mean reversion overlay
5. explore mutated regime-filtered momentum

## Self-review checkpoint

Checkpoint after 10 trials: 0 kept; dominant failures: unknown rejection (10x).

## Locked holdout control

`2024-12-01` through `2026-12-01` remains locked until the final commit. No iteration may train, select, or validate on it.
