# Loopagent State

## Current best metrics

- Best experiment: `v2-trial-036` — exploit best trial v1-trial-030: mutate max_gross 0.9703416771282753→1.0, regime_window 169→220, w_avwap 0.8700593072658516→1.072990729387367
- IS Sharpe: 0.886
- Validation Sharpe: 1.640
- Validation MaxDD: -7.08%
- Validation annual one-way turnover: 23.05x
- Trials completed in Session 1 vector loop: 40
- Last commit hash: `bf795d2`
- Active branch: `session-1-autoresearch-vector`

## Active bottlenecks

- harness empty-reason bug false rejection (corrected at trial 16) (15x)
- validation Sharpe 1.508 did not improve incumbent 1.616 (1x)
- validation Sharpe 1.523 did not improve incumbent 1.584 (1x)
- validation Sharpe 1.536 did not improve incumbent 1.625 (1x)
- validation Sharpe 1.538 did not improve incumbent 1.616 (1x)
- Validation sample is short; parameter-neighbor instability and turnover are the main rejection causes.
- Carry is only a total-return/volatility proxy because no financing, yield, or term-structure feed is in scope.

## Next 5 untested hypotheses

1. exploit best trial v1-trial-030: mutate regime_window 169→126, vol_target 0.12→0.09910651893326407, w_trend 0.11410834324455751→0.2591797111042843
2. exploit best trial v1-trial-030: mutate regime_strength 0.65→0.6346396513936656, trend_window 95→109, w_trend 0.11410834324455751→0.0
3. exploit best trial v1-trial-030: mutate carry_lookback 141→92, regime_window 169→192, w_momentum 0.3412918886175622→0.34541503625255376
4. exploit best trial v1-trial-030: mutate mom_lookback 86→109, top_n 6→7
5. exploit best trial v1-trial-030: mutate mom_lookback 86→125, rev_lookback 4→3, vol_window 56→51

## Self-review checkpoint

Checkpoint after 40 trials: 12 kept; dominant failures: harness empty-reason bug false rejection (corrected at trial 16) (15x); validation Sharpe 1.508 did not improve incumbent 1.616 (1x); validation Sharpe 1.523 did not improve incumbent 1.584 (1x); validation Sharpe 1.536 did not improve incumbent 1.625 (1x); validation Sharpe 1.538 did not improve incumbent 1.616 (1x).

## Locked holdout control

`2024-12-01` through `2026-12-01` remains locked until the final commit. No iteration may train, select, or validate on it.
