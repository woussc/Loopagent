# Loopagent State

## Current best metrics

- Best experiment: `v3-trial-063` — Using a faster 63-day volatility window with slightly tighter concentration (top_n=7, max_weight=0.18) and a 25-day rebalance cadence in monthly_parity should improve responsiveness to regime shifts while keeping turnover and estimation noise low.
- IS Sharpe: 0.427
- Validation Sharpe: 1.716
- Validation MaxDD: -6.32%
- Validation annual one-way turnover: 1.08x
- Trials completed in vector loop: 66
- Last commit hash: `0c02e1d`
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
5. explore structural template: vol-targeted defensive parity

## Self-review checkpoint

Iteration checkpoint complete; locked holdout not consumed.

## Locked holdout control

`2024-12-01` through `2026-12-01` is forbidden during iteration. No trial may train, select, or validate on it; each research round may consume it once only after selection is frozen.

## Latest auditor diagnosis

- Last run: `2026-12-18T12:12:36Z`
- Track A leakage red-team: `PASS`
- Track B overfit gate: `FAIL`; DSR `0.061`, PBO `0.000`, retention `129.5%`, N_trials `66`
- Track C allocator loop: globally approved `none`; clean allocator diagnostics `hierarchical_risk_parity, nested_clusters_cvar`; flagged `inverse_volatility, distributionally_robust_cvar`
- Data provenance: `qlib_backtest_reports`

### Root-cause feedback for future loops
- Overfit gate rejection: DSR 0.0612 < 0.950 (n_trials=66)
- `inverse_volatility`: crisis regime weakness: 2020 Sharpe 1.95, 2022 Sharpe -2.19
- `hierarchical_risk_parity`: passed allocator stress/tail diagnostics
- `distributionally_robust_cvar`: crisis regime weakness: 2020 Sharpe 0.66, 2022 Sharpe -1.78
- `nested_clusters_cvar`: passed allocator stress/tail diagnostics

## Operational instructions for future loops

- Do not increase signal complexity when any overfit gate fails; first reduce effective trial count and freeze validation splits.
- Treat future-mutation leakage tests as a hard stop: no optimization or allocator experiment counts as evidence while they fail.
- Reuse this auditor's exact CPCV purging/embargo settings before changing Session 1 or Session 2 hypotheses.
