# Loopagent State

## Current best metrics

- Best experiment: `v2-trial-036` — exploit best trial v1-trial-030: mutate max_gross 0.9703416771282753→1.0, regime_window 169→220, w_avwap 0.8700593072658516→1.072990729387367
- IS Sharpe: 0.886
- Validation Sharpe: 1.640
- Validation MaxDD: -7.08%
- Validation annual one-way turnover: 23.05x
- Trials completed in vector loop: 41
- Last commit hash: `86cc40e`
- Active branch: `session-1-autoresearch-vector`

## Active bottlenecks

- harness empty-reason bug false rejection (corrected at trial 16) (15x)
- validation Sharpe 1.440 did not improve incumbent 1.640 (1x)
- validation Sharpe 1.508 did not improve incumbent 1.616 (1x)
- validation Sharpe 1.523 did not improve incumbent 1.584 (1x)
- validation Sharpe 1.536 did not improve incumbent 1.625 (1x)
- Validation sample is short; parameter-neighbor instability and turnover are the main rejection causes.
- `v2-trial-036` was regime-overfit: validation Sharpe 1.640 versus IS Sharpe 0.886 preceded locked Sharpe -0.479.
- The Round 2 winner's exponential smoothing diluted intended `top_n=6` breadth into about 19.94 nonzero positions out of 20; future rounds use sparse low-degree structural templates instead.
- Carry is only a total-return/volatility proxy because no financing, yield, or term-structure feed is in scope.

## Next 5 untested hypotheses

1. Explore structural template: cross-asset trend with IEF/cash canary filter.
2. Explore structural template: low-turnover monthly inverse-volatility parity.
3. Explore structural template: vol-targeted defensive parity.
4. Exploit the best surviving structural template only after all three families have artifact evidence.
5. Add breadth-consistency and drift-aware turnover audits before any return to daily-rebalanced candidates.

## Self-review checkpoint

Finalized round v2 after one superseding locked-holdout run; see 01_autoresearch_vector/results/REPORT.md. Standalone headless infrastructure now routes round v3 iteration through `python -m 01_autoresearch_vector.run_loop --iterations 10 --llm-provider none`; no additional locked holdout was consumed.

## Locked holdout control

`2024-12-01` through `2026-12-01` is forbidden during iteration. No trial may train, select, or validate on it; each research round may consume it once only after selection is frozen.
