# Loopagent State

## Current best metrics

- Best experiment: `v3-trial-058` — Broadening the monthly inverse-volatility parity basket to top_n=10 with a lower max_weight=0.15 reduces idiosyncratic concentration risk, while shortening vol_window to 63 trading days allows volatility targeting to adapt faster to regime shifts without increasing rebalance turnover.
- IS Sharpe: 0.523
- Validation Sharpe: 1.495
- Validation MaxDD: -7.40%
- Validation annual one-way turnover: 0.83x
- Trials completed in vector loop: 60
- Last commit hash: `943f5e9`
- Active branch: `main`

## Active bottlenecks

- harness empty-reason bug false rejection (corrected at trial 16) (15x)
- mutation provider exception: RuntimeError: mutation provider HTTP 404: {
  "error": {
    "code": 404,
    "me (10x)
- validation Sharpe 0.450 did not improve incumbent 0.495 (1x)
- validation Sharpe 0.716 did not improve incumbent 1.495 (1x)
- validation Sharpe 1.440 did not improve incumbent 1.640 (1x)
- Validation sample is short; parameter-neighbor instability and turnover are the main rejection causes.
- Carry is only a total-return/volatility proxy because no financing, yield, or term-structure feed is in scope.

## Next 5 untested hypotheses

1. explore structural template: vol-targeted defensive parity
2. explore structural template: VUCA Edge Generator v2: multi-asset TSMOM, credit dampener, safe-haven rotation, correlation-spike dampener
3. exploit structural monthly_parity from v3-trial-054: low-DOF neighborhood mutation
4. explore structural template: VUCA Edge Generator v2: multi-asset TSMOM, credit dampener, safe-haven rotation, correlation-spike dampener
5. explore structural template: cross-asset trend with IEF/cash canary filter

## Self-review checkpoint

Checkpoint after 60 trials: 15 kept; dominant failures: harness empty-reason bug false rejection (corrected at trial 16) (15x); mutation provider exception: RuntimeError: mutation provider HTTP 404: {
  "error": {
    "code": 404,
    "me (10x); validation Sharpe 0.450 did not improve incumbent 0.495 (1x); validation Sharpe 0.716 did not improve incumbent 1.495 (1x); validation Sharpe 1.440 did not improve incumbent 1.640 (1x).

## Locked holdout control

`2024-12-01` through `2026-12-01` is forbidden during iteration. No trial may train, select, or validate on it; each research round may consume it once only after selection is frozen.
