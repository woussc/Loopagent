# Loopagent State

## Current best metrics

- Best experiment: `v3-trial-054` — Replacing the binary canary filter with a 7-asset monthly inverse-volatility parity portfolio using a 63-day volatility window and an 11% volatility target should reduce whipsaw turnover and improve risk-adjusted returns through broader diversification.
- IS Sharpe: 0.429
- Validation Sharpe: 1.525
- Validation MaxDD: -6.27%
- Validation annual one-way turnover: 0.93x
- Trials completed in vector loop: 56
- Last commit hash: `15bf2b3`
- Active branch: `main`

## Active bottlenecks

- harness empty-reason bug false rejection (corrected at trial 16) (15x)
- mutation provider exception: RuntimeError: mutation provider HTTP 404: {
  "error": {
    "code": 404,
    "me (10x)
- validation Sharpe 0.450 did not improve incumbent 0.495 (1x)
- validation Sharpe 1.440 did not improve incumbent 1.640 (1x)
- validation Sharpe 1.469 did not improve incumbent 1.525 (1x)
- Validation sample is short; parameter-neighbor instability and turnover are the main rejection causes.
- Carry is only a total-return/volatility proxy because no financing, yield, or term-structure feed is in scope.

## Next 5 untested hypotheses

1. explore structural template: vol-targeted defensive parity
2. explore structural template: VUCA multi-asset TSMOM with HYG/IEF credit dampener and fast-vol circuit breaker
3. exploit structural monthly_parity from v3-trial-054: low-DOF neighborhood mutation
4. exploit structural monthly_parity from v3-trial-054: low-DOF neighborhood mutation
5. explore structural template: VUCA multi-asset TSMOM with HYG/IEF credit dampener and fast-vol circuit breaker

## Self-review checkpoint

Iteration checkpoint complete; locked holdout not consumed.

## Locked holdout control

`2024-12-01` through `2026-12-01` is forbidden during iteration. No trial may train, select, or validate on it; each research round may consume it once only after selection is frozen.

## Latest auditor diagnosis

- Last run: `2026-12-18T03:47:09Z`
- Track A leakage red-team: `PASS`
- Track B overfit gate: `FAIL`; DSR `0.069`, PBO `0.000`, retention `129.5%`, N_trials `56`
- Track C allocator loop: globally approved `none`; clean allocator diagnostics `hierarchical_risk_parity, nested_clusters_cvar`; flagged `inverse_volatility, distributionally_robust_cvar`
- Data provenance: `qlib_backtest_reports`

### Root-cause feedback for future loops
- Overfit gate rejection: DSR 0.0692 < 0.950 (n_trials=56)
- `inverse_volatility`: crisis regime weakness: 2020 Sharpe 1.95, 2022 Sharpe -2.19
- `hierarchical_risk_parity`: passed allocator stress/tail diagnostics
- `distributionally_robust_cvar`: crisis regime weakness: 2020 Sharpe 0.66, 2022 Sharpe -1.78
- `nested_clusters_cvar`: passed allocator stress/tail diagnostics

## Operational instructions for future loops

- Do not increase signal complexity when any overfit gate fails; first reduce effective trial count and freeze validation splits.
- Treat future-mutation leakage tests as a hard stop: no optimization or allocator experiment counts as evidence while they fail.
- Reuse this auditor's exact CPCV purging/embargo settings before changing Session 1 or Session 2 hypotheses.
