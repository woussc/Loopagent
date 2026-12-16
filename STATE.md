# Loopagent State

## Current best metrics

- No surviving strategy yet.
- Trials completed in vector loop: 46
- Last commit hash: `7636c2f`
- Active branch: `main`

## Active bottlenecks

- harness empty-reason bug false rejection (corrected at trial 16) (15x)
- mutation provider exception: RuntimeError: mutation provider HTTP 404: {
  "error": {
    "code": 404,
    "me (5x)
- validation Sharpe 1.440 did not improve incumbent 1.640 (1x)
- validation Sharpe 1.508 did not improve incumbent 1.616 (1x)
- validation Sharpe 1.523 did not improve incumbent 1.584 (1x)
- Validation sample is short; parameter-neighbor instability and turnover are the main rejection causes.
- Carry is only a total-return/volatility proxy because no financing, yield, or term-structure feed is in scope.

## Next 5 untested hypotheses

1. explore structural template: cross-asset trend with IEF/cash canary filter
2. explore structural template: low-turnover monthly inverse-volatility parity
3. explore structural template: vol-targeted defensive parity
4. explore structural template: low-turnover monthly inverse-volatility parity
5. explore structural template: low-turnover monthly inverse-volatility parity

## Self-review checkpoint

No candidate survived; locked holdout not consumed.

## Locked holdout control

`2024-12-01` through `2026-12-01` is forbidden during iteration. No trial may train, select, or validate on it; each research round may consume it once only after selection is frozen.

## Latest auditor diagnosis

- Last run: `2026-12-16T16:46:07Z`
- Track A leakage red-team: `PASS`
- Track B overfit gate: `FAIL`; DSR `0.080`, PBO `0.000`, retention `129.5%`, N_trials `46`
- Track C allocator loop: globally approved `none`; clean allocator diagnostics `hierarchical_risk_parity, nested_clusters_cvar`; flagged `inverse_volatility, distributionally_robust_cvar`
- Data provenance: `qlib_backtest_reports`

### Root-cause feedback for future loops
- Overfit gate rejection: DSR 0.0800 < 0.950 (n_trials=46)
- `inverse_volatility`: crisis regime weakness: 2020 Sharpe 1.95, 2022 Sharpe -2.19
- `hierarchical_risk_parity`: passed allocator stress/tail diagnostics
- `distributionally_robust_cvar`: crisis regime weakness: 2020 Sharpe 0.66, 2022 Sharpe -1.78
- `nested_clusters_cvar`: passed allocator stress/tail diagnostics

## Operational instructions for future loops

- Do not increase signal complexity when any overfit gate fails; first reduce effective trial count and freeze validation splits.
- Treat future-mutation leakage tests as a hard stop: no optimization or allocator experiment counts as evidence while they fail.
- Reuse this auditor's exact CPCV purging/embargo settings before changing Session 1 or Session 2 hypotheses.
