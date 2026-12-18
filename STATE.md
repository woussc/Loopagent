# Loopagent State

## Current best metrics

- Best experiment: `v3-trial-063` — Using a faster 63-day volatility window with slightly tighter concentration (top_n=7, max_weight=0.18) and a 25-day rebalance cadence in monthly_parity should improve responsiveness to regime shifts while keeping turnover and estimation noise low.
- IS Sharpe: 0.427
- Validation Sharpe: 1.716
- Validation MaxDD: -6.32%
- Validation annual one-way turnover: 1.08x
- Trials completed in vector loop: 71
- Last commit hash: `e2c6c9f`
- Active branch: `main`

## Active bottlenecks

- harness empty-reason bug false rejection (corrected at trial 16) (15x)
- mutation provider exception: RuntimeError: mutation provider HTTP 404: {
  "error": {
    "code": 404,
    "me (10x)
- validation Sharpe 1.462 did not improve incumbent 1.495 (2x)
- in-sample Sharpe 0.534 below VUCA floor 0.70 (1x)
- validation Sharpe 0.450 did not improve incumbent 0.495 (1x)
- Validation sample is short; parameter-neighbor instability and turnover are the main rejection causes.
- Carry is only a total-return/volatility proxy because no financing, yield, or term-structure feed is in scope.

## Next 5 untested hypotheses

1. explore structural template: vol-targeted defensive parity
2. exploit structural monthly_parity from v3-trial-063: low-DOF neighborhood mutation
3. explore structural template: cross-asset trend with IEF/cash canary filter
4. exploit structural monthly_parity from v3-trial-063: low-DOF neighborhood mutation
5. exploit structural monthly_parity from v3-trial-063: low-DOF neighborhood mutation

## Self-review checkpoint

Iteration checkpoint complete; locked holdout not consumed.

## Locked holdout control

`2024-12-01` through `2026-12-01` is forbidden during iteration. No trial may train, select, or validate on it; each research round may consume it once only after selection is frozen.

## Latest auditor diagnosis

- Last run: `2026-12-18T12:59:03Z`
- Track A leakage red-team: `PASS`
- Track B overfit gate: `ERROR`; no valid strategy backtest metrics
- Track C allocator loop: globally approved `none`; clean allocator diagnostics `hierarchical_risk_parity, nested_clusters_cvar`; flagged `inverse_volatility, distributionally_robust_cvar`
- Data provenance: `public-etf-yfinance`

### Root-cause feedback for future loops
- Overfit gate infrastructure/data error: no valid strategy evidence; fix the auditor input before issuing strategy remediation.
- `inverse_volatility`: crisis regime weakness: 2020 Sharpe 1.95, 2022 Sharpe -2.19
- `hierarchical_risk_parity`: passed allocator stress/tail diagnostics
- `distributionally_robust_cvar`: crisis regime weakness: 2020 Sharpe 0.66, 2022 Sharpe -1.78
- `nested_clusters_cvar`: passed allocator stress/tail diagnostics

## Operational instructions for future loops

- Do not increase signal complexity when any overfit gate fails; first reduce effective trial count and freeze validation splits.
- Treat future-mutation leakage tests as a hard stop: no optimization or allocator experiment counts as evidence while they fail.
- Reuse this auditor's exact CPCV purging/embargo settings before changing Session 1 or Session 2 hypotheses.
