# Next Hypotheses

The auditor appends structured, root-cause-oriented hypotheses here whenever a strategy is rejected. Entries are consumed by future Session 1 and Session 2 loops.

## Diagnosis: why `v2-trial-036` failed the 2025-2026 locked holdout

Frozen evidence, without rerunning the holdout:

- Validation Sharpe was 1.640 versus IS Sharpe 0.886, then locked Sharpe fell to -0.479, locked CAGR to -4.12%, and locked max drawdown to -8.73%. That validation-minus-IS gap is direct evidence of regime-sensitive selection rather than a robust edge.
- The winning parameter vector had 19 mutable degrees of freedom. Its dominant terms were medium-lookback momentum (`mom_lookback=86`, `w_momentum=0.341`) and AVWAP deviation (`w_avwap=1.073`), with additional trend, carry, regime, smoothing, concentration, and volatility-target controls. This is too much model complexity for a 23-month validation window.
- Although `top_n=6` suggested concentration, `smooth_span=5` exponentially smoothed target weights without ever truncating residual weights to zero. In the frozen `signals_v2.parquet`, the candidate held an average of 19.94 nonzero positions out of 20 in both validation and locked windows. The intended top-N selection was therefore economically diluted into broad, stale exposure.
- Validation annual one-way target turnover was 23.05x. High turnover plus daily target-percent drift means the candidate was effectively a fast rotational portfolio; choppy or reversing 2025-2026 cross-asset leadership can repeatedly reverse entries after costs even when local parameter-neighbor Sharpe is stable.
- Local stability passed (worst drop 5.61%), but that test only checks small parameter perturbations inside the same historical regime. It does not protect against a conditional regime change in momentum/AVWAP leadership.
- Monte Carlo bust probability of 0.2% was fitted mostly to the same favorable return distribution and should not be interpreted as independent forward regime risk.

## Regions future automated runs must avoid

1. Do not mutate or re-enter the high-degree-of-freedom `v2-trial-036` neighborhood: combined momentum/AVWAP/carry/regime/smoothing overlays with 15+ mutable parameters, daily rebalancing, or annual target turnover above roughly 10x.
2. Do not use exponential or rolling smoothing of sparse position memberships unless weights are explicitly truncated to zero after smoothing; verify realized nonzero breadth matches the intended `top_n` or structural sleeve count.
3. Do not interpret validation Sharpe much above IS Sharpe as evidence of robustness. Treat a large validation-IS Sharpe gap as a regime-overfitting warning even when the formal keep gate passes.
4. Do not use Monte Carlo bust probability as a substitute for regime-shift evidence.

## Priority hypotheses for the next automated round

1. Cross-asset trend plus cash/IEF canary: 3-8 low-dimensional momentum/trend parameters, monthly or semi-monthly sparse rebalance, explicit zero cash state when the canary is risk-off.
2. Low-turnover monthly inverse-volatility parity across liquid ETFs and crypto, with realized nonzero breadth constrained to the selected sleeve count.
3. Vol-targeted defensive parity using IEF/TLT/LQD/GLD only, with volatility targeting and a hard maximum gross exposure.
4. Add a breadth-consistency hostile audit that compares realized nonzero holdings with the intended structural breadth before any candidate can be kept.
5. Add a turnover budget gate and report both target-change turnover and vectorbt drift-induced rebalance turnover before considering any daily-rebalanced candidate.
