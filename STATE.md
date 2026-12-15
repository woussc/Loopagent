# Loopagent State

## Current best metrics

- Best experiment: `v1-trial-030` — exploit best trial v1-trial-028 with Gaussian neighborhood mutation
- IS Sharpe: 1.072
- Validation Sharpe: 1.644
- Validation MaxDD: -5.86%
- Validation annual one-way turnover: 22.19x
- Trials completed in Session 1 vector loop: 31
- Last commit hash: `ec7727b`
- Active branch: `session-1-autoresearch-vector`

## Concurrent session state

- `ml_signals_v2.parquet`: not present yet; auditor discovery adapter enabled.
- Active branch target: `session-2-qlib-rd-loop`.
- Session 2 objective: autonomous Qlib/RD-Agent-style factor-mining loop under `02_qlib_rd_loop/`.

## Active quality gates

- Future-mutation leakage red-team: required pass.
- Deflated Sharpe Ratio: `DSR >= 0.95`.
- Probability of Backtest Overfitting: `PBO <= 0.30`.
- Out-of-sample retention: `OOS Sharpe >= 50% of IS Sharpe`.

## Active bottlenecks

- harness empty-reason bug false rejection (corrected at trial 16) (15x)
- validation Sharpe 1.523 did not improve incumbent 1.584 (1x)
- validation Sharpe 1.536 did not improve incumbent 1.625 (1x)
- validation Sharpe 1.558 did not improve incumbent 1.565 (1x)
- validation Sharpe 1.558 did not improve incumbent 1.630 (1x)
- Validation sample is short; parameter-neighbor instability and turnover are the main rejection causes.
- Carry is only a total-return/volatility proxy because no financing, yield, or term-structure feed is in scope.

## Next 5 untested hypotheses

1. exploit best trial v1-trial-030: mutate max_weight 0.18125440023681755→0.12195914490154829, top_n 6→7, w_avwap 0.8700593072658516→0.8629050301381801
2. exploit best trial v1-trial-030: mutate max_weight 0.18125440023681755→0.18281672295757664, regime_vol_cap 0.38602752226808057→0.4057233618072134, w_carry 0.032760203269618864→0.21150373970232506
3. exploit best trial v1-trial-030: mutate max_weight 0.18125440023681755→0.18811008525637216, vol_target 0.12→0.13628469105404686, w_momentum 0.3412918886175622→0.7024739149738908
4. exploit best trial v1-trial-030: mutate vol_target 0.12→0.12862172375648329, vol_window 56→70, w_reversal 0.0→0.1703327674283254
5. exploit best trial v1-trial-030: mutate max_gross 0.9703416771282753→1.0, regime_window 169→220, w_avwap 0.8700593072658516→1.072990729387367

## Self-review checkpoint

Finalized after locked-holdout single run; report/state wording corrected without reusing locked holdout.

## Temporal governance

- Session 1 IS: 2015-01-01 through 2022-12-31.
- Session 1 validation: 2023-01-01 through 2024-11-30.
- Session 2 train: 2015-01-01 through 2021-12-31.
- Session 2 validation: 2022-01-01 through 2024-11-30.
- Locked holdout: 2024-12-01 through 2026-12-01; evaluate once only after model selection is frozen.

## Latest auditor diagnosis

No audit has completed yet.

## Status log

- 2026-12-15: Session 2 bootstrapped after reconciling the pre-existing governance baseline.
- 2026-12-15: Session 1 completed 31 vector-loop trials and finalized locked-holdout evidence.
