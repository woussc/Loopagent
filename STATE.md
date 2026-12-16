# Loopagent State

## Current best metrics

- Best experiment: `v2-trial-032` — exploit best trial v1-trial-030: mutate max_weight 0.18125440023681755→0.12195914490154829, top_n 6→7, w_avwap 0.8700593072658516→0.8629050301381801
- IS Sharpe: 0.961
- Validation Sharpe: 1.616
- Validation MaxDD: -6.49%
- Validation annual one-way turnover: 20.35x
- Trials completed in Session 1 vector loop: 32
- Last commit hash: `cc1b04a`
- Active branch: `session-1-autoresearch-vector`

## Active bottlenecks

- harness empty-reason bug false rejection (corrected at trial 16) (15x)
- validation Sharpe 1.523 did not improve incumbent 1.584 (1x)
- validation Sharpe 1.536 did not improve incumbent 1.625 (1x)
- validation Sharpe 1.558 did not improve incumbent 1.565 (1x)
- validation Sharpe 1.558 did not improve incumbent 1.630 (1x)
- Validation sample is short; parameter-neighbor instability and turnover are the main rejection causes.
- Carry is only a total-return/volatility proxy because no financing, yield, or term-structure feed is in scope.

## Next 5 untested hypotheses

1. exploit best trial v1-trial-030: mutate max_weight 0.18125440023681755→0.18281672295757664, regime_vol_cap 0.38602752226808057→0.4057233618072134, w_carry 0.032760203269618864→0.21150373970232506
2. exploit best trial v1-trial-030: mutate max_weight 0.18125440023681755→0.18811008525637216, vol_target 0.12→0.13628469105404686, w_momentum 0.3412918886175622→0.7024739149738908
3. exploit best trial v1-trial-030: mutate vol_target 0.12→0.12862172375648329, vol_window 56→70, w_reversal 0.0→0.1703327674283254
4. exploit best trial v1-trial-030: mutate max_gross 0.9703416771282753→1.0, regime_window 169→220, w_avwap 0.8700593072658516→1.072990729387367
5. exploit best trial v1-trial-030: mutate max_weight 0.18125440023681755→0.15388515892012528, regime_vol_cap 0.38602752226808057→0.3807651879718708, trend_window 95→86

## Self-review checkpoint

No checkpoint reached yet.

## Locked holdout control

`2024-12-01` through `2026-12-01` remains locked until the final commit. No iteration may train, select, or validate on it.
