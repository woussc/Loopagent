# Loopagent State

## Current best metrics

- Best experiment: `v2-trial-032` — exploit best trial v1-trial-030: mutate max_weight 0.18125440023681755→0.12195914490154829, top_n 6→7, w_avwap 0.8700593072658516→0.8629050301381801
- IS Sharpe: 0.961
- Validation Sharpe: 1.616
- Validation MaxDD: -6.49%
- Validation annual one-way turnover: 20.35x
- Trials completed in Session 1 vector loop: 35
- Last commit hash: `01ea734`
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

1. exploit best trial v1-trial-030: mutate max_gross 0.9703416771282753→1.0, regime_window 169→220, w_avwap 0.8700593072658516→1.072990729387367
2. exploit best trial v1-trial-030: mutate max_weight 0.18125440023681755→0.15388515892012528, regime_vol_cap 0.38602752226808057→0.3807651879718708, trend_window 95→86
3. exploit best trial v1-trial-030: mutate min_score -0.05436261304708333→-0.049455603771404615, regime_window 169→152, w_avwap 0.8700593072658516→0.8250228747551285
4. exploit best trial v1-trial-030: mutate max_weight 0.18125440023681755→0.24351329433832983, vol_target 0.12→0.13326764796421592
5. exploit best trial v1-trial-030: mutate min_score -0.05436261304708333→-0.10356408570236295, trend_window 95→90, vol_window 56→52

## Self-review checkpoint

Checkpoint after 35 trials: 11 kept; dominant failures: harness empty-reason bug false rejection (corrected at trial 16) (15x); validation Sharpe 1.508 did not improve incumbent 1.616 (1x); validation Sharpe 1.523 did not improve incumbent 1.584 (1x); validation Sharpe 1.536 did not improve incumbent 1.625 (1x); validation Sharpe 1.538 did not improve incumbent 1.616 (1x).

## Locked holdout control

`2024-12-01` through `2026-12-01` remains locked until the final commit. No iteration may train, select, or validate on it.
