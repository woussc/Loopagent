# Loopagent State

## Current best metrics

- No surviving strategy yet.
- Trials completed in vector loop: 51
- Last commit hash: `075b6ae`
- Active branch: `main`

## Active bottlenecks

- harness empty-reason bug false rejection (corrected at trial 16) (15x)
- mutation provider exception: RuntimeError: mutation provider HTTP 404: {
  "error": {
    "code": 404,
    "me (10x)
- validation Sharpe 1.440 did not improve incumbent 1.640 (1x)
- validation Sharpe 1.508 did not improve incumbent 1.616 (1x)
- validation Sharpe 1.523 did not improve incumbent 1.584 (1x)
- Validation sample is short; parameter-neighbor instability and turnover are the main rejection causes.
- Carry is only a total-return/volatility proxy because no financing, yield, or term-structure feed is in scope.

## Next 5 untested hypotheses

1. explore structural template: cross-asset trend with IEF/cash canary filter
2. explore structural template: low-turnover monthly inverse-volatility parity
3. explore structural template: vol-targeted defensive parity
4. explore structural template: cross-asset trend with IEF/cash canary filter
5. explore structural template: cross-asset trend with IEF/cash canary filter

## Self-review checkpoint

Checkpoint after 51 trials: 12 kept; dominant failures: harness empty-reason bug false rejection (corrected at trial 16) (15x); mutation provider exception: RuntimeError: mutation provider HTTP 404: {
  "error": {
    "code": 404,
    "me (10x); validation Sharpe 1.440 did not improve incumbent 1.640 (1x); validation Sharpe 1.508 did not improve incumbent 1.616 (1x); validation Sharpe 1.523 did not improve incumbent 1.584 (1x).

## Locked holdout control

`2024-12-01` through `2026-12-01` is forbidden during iteration. No trial may train, select, or validate on it; each research round may consume it once only after selection is frozen.
