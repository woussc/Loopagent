# Loopagent State

## Current best metrics

- Best experiment: `v3-trial-052` — Extending the trend filter to 210 trading days and smoothing volatility estimation to 84 days while concentrating into top 4 assets with a 0.45 defensive weight reduces whipsaw turnover and improves drawdown protection during protracted risk-off regimes.
- IS Sharpe: 1.006
- Validation Sharpe: 0.495
- Validation MaxDD: -31.44%
- Validation annual one-way turnover: 6.06x
- Trials completed in vector loop: 53
- Last commit hash: `3d1f6ed`
- Active branch: `main`

## Active bottlenecks

- harness empty-reason bug false rejection (corrected at trial 16) (15x)
- mutation provider exception: RuntimeError: mutation provider HTTP 404: {
  "error": {
    "code": 404,
    "me (10x)
- validation Sharpe 0.450 did not improve incumbent 0.495 (1x)
- validation Sharpe 1.440 did not improve incumbent 1.640 (1x)
- validation Sharpe 1.508 did not improve incumbent 1.616 (1x)
- Validation sample is short; parameter-neighbor instability and turnover are the main rejection causes.
- Carry is only a total-return/volatility proxy because no financing, yield, or term-structure feed is in scope.

## Next 5 untested hypotheses

1. explore structural template: low-turnover monthly inverse-volatility parity
2. explore structural template: vol-targeted defensive parity
3. explore structural template: VUCA multi-asset TSMOM with HYG/IEF credit dampener and fast-vol circuit breaker
4. exploit structural trend_canary from v3-trial-052: low-DOF neighborhood mutation
5. exploit structural trend_canary from v3-trial-052: low-DOF neighborhood mutation

## Self-review checkpoint

No checkpoint reached yet.

## Locked holdout control

`2024-12-01` through `2026-12-01` is forbidden during iteration. No trial may train, select, or validate on it; each research round may consume it once only after selection is frozen.
