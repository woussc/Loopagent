# Loopagent State

## Current best metrics

- Best experiment: `v3-trial-063` — Using a faster 63-day volatility window with slightly tighter concentration (top_n=7, max_weight=0.18) and a 25-day rebalance cadence in monthly_parity should improve responsiveness to regime shifts while keeping turnover and estimation noise low.
- IS Sharpe: 0.427
- Validation Sharpe: 1.716
- Validation MaxDD: -6.32%
- Validation annual one-way turnover: 1.08x
- Trials completed in vector loop: 65
- Last commit hash: `3c9e920`
- Active branch: `main`

## Active bottlenecks

- harness empty-reason bug false rejection (corrected at trial 16) (15x)
- mutation provider exception: RuntimeError: mutation provider HTTP 404: {
  "error": {
    "code": 404,
    "me (10x)
- validation Sharpe 1.462 did not improve incumbent 1.495 (2x)
- validation Sharpe 0.450 did not improve incumbent 0.495 (1x)
- validation Sharpe 0.716 did not improve incumbent 1.495 (1x)
- Validation sample is short; parameter-neighbor instability and turnover are the main rejection causes.
- Carry is only a total-return/volatility proxy because no financing, yield, or term-structure feed is in scope.

## Next 5 untested hypotheses

1. explore structural template: vol-targeted defensive parity
2. explore structural template: VUCA Edge Generator v2: multi-asset TSMOM, credit dampener, safe-haven rotation, correlation-spike dampener
3. exploit structural monthly_parity from v3-trial-063: low-DOF neighborhood mutation
4. exploit structural monthly_parity from v3-trial-063: low-DOF neighborhood mutation
5. exploit structural monthly_parity from v3-trial-063: low-DOF neighborhood mutation

## Self-review checkpoint

Checkpoint after 65 trials: 16 kept; dominant failures: harness empty-reason bug false rejection (corrected at trial 16) (15x); mutation provider exception: RuntimeError: mutation provider HTTP 404: {
  "error": {
    "code": 404,
    "me (10x); validation Sharpe 1.462 did not improve incumbent 1.495 (2x); validation Sharpe 0.450 did not improve incumbent 0.495 (1x); validation Sharpe 0.716 did not improve incumbent 1.495 (1x).

## Locked holdout control

`2024-12-01` through `2026-12-01` is forbidden during iteration. No trial may train, select, or validate on it; each research round may consume it once only after selection is frozen.
