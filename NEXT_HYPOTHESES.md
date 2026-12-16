# Next Hypotheses

Entries are consumed by the autonomous loops. The vector-research and Nautilus-execution queues are separate so a structural research hypothesis is not confused with an execution-microstructure hypothesis.

## Vector research: diagnosis of `v2-trial-036`

Frozen evidence, without rerunning the holdout:

- Validation Sharpe was 1.640 versus IS Sharpe 0.886, then locked Sharpe fell to -0.479, locked CAGR to -4.12%, and locked max drawdown to -8.73%. That validation-minus-IS gap is direct evidence of regime-sensitive selection rather than a robust edge.
- The winning parameter vector had 19 mutable degrees of freedom. Its dominant terms were medium-lookback momentum (`mom_lookback=86`, `w_momentum=0.341`) and AVWAP deviation (`w_avwap=1.073`), with additional trend, carry, regime, smoothing, concentration, and volatility-target controls. This is too much model complexity for a 23-month validation window.
- Although `top_n=6` suggested concentration, `smooth_span=5` exponentially smoothed target weights without truncating residual weights to zero. In frozen `signals_v2.parquet`, the candidate held an average of 19.94 nonzero positions out of 20 in both validation and locked windows. The intended top-N selection was therefore economically diluted into broad, stale exposure.
- Validation annual one-way target turnover was 23.05x. High turnover plus daily target-percent drift means the candidate was effectively a fast rotational portfolio; choppy or reversing 2025-2026 cross-asset leadership can repeatedly reverse entries after costs even when local parameter-neighbor Sharpe is stable.
- Local stability passed (worst drop 5.61%), but that test only checks small parameter perturbations inside the same historical regime. It does not protect against a conditional regime change in momentum/AVWAP leadership.
- Monte Carlo bust probability of 0.2% was fitted mostly to the same favorable return distribution and is not independent forward regime-risk evidence.

## Vector research: regions to avoid

1. Do not mutate or re-enter the high-degree-of-freedom `v2-trial-036` neighborhood: combined momentum/AVWAP/carry/regime/smoothing overlays with 15+ mutable parameters, daily rebalancing, or annual target turnover above roughly 10x.
2. Do not use exponential or rolling smoothing of sparse position memberships unless weights are explicitly truncated to zero after smoothing; verify realized nonzero breadth matches the intended `top_n` or structural sleeve count.
3. Do not interpret validation Sharpe much above IS Sharpe as evidence of robustness. Treat a large validation-IS Sharpe gap as a regime-overfitting warning even when the formal keep gate passes.
4. Do not use Monte Carlo bust probability as a substitute for regime-shift evidence.

## Vector research: priority hypotheses

1. Cross-asset trend plus cash/IEF canary: 3-8 low-dimensional momentum/trend parameters, monthly or semi-monthly sparse rebalance, explicit zero cash state when the canary is risk-off.
2. Low-turnover monthly inverse-volatility parity across liquid ETFs and crypto, with realized nonzero breadth constrained to the selected sleeve count.
3. Vol-targeted defensive parity using IEF/TLT/LQD/GLD only, with volatility targeting and a hard maximum gross exposure.
4. Add a breadth-consistency hostile audit that compares realized nonzero holdings with intended structural breadth before any candidate can be kept.
5. Add a turnover budget gate and report both target-change turnover and vectorbt drift-induced rebalance turnover before considering any daily-rebalanced candidate.

## Nautilus execution: priority hypotheses

1. **Reduce execution decay without increasing turnover.** Test passive limit-order placement at or inside the close-derived spread versus the current market-order implementation. Compare fill rate, turnover, ending equity, and Sharpe decay across all three friction cases.
2. **Make the dead-band adaptive.** Replace the fixed 0.06 winner with volatility-scaled or turnover-scaled dead-bands. Require monotonic stress degradation and log every trial to `EXPERIMENTS.jsonl`.
3. **Use non-empty upstream approved strategies when available.** If a real `03_auditor_skfolio/results/approved_strategies.json` artifact appears, validate parameter mapping and compare it against the fallback rather than assuming it is superior.
4. **Strengthen the overfitting audit.** Replace the lightweight PBO proxy with a proper combinatorially symmetric cross-validation implementation or integrate a pinned skfolio-compatible implementation if dependency cost is acceptable.
5. **Expand risk-negative tests.** Add event-driven tests proving leverage and turnover caps cannot trap an existing position and that the daily-loss kill switch remains triggered after flattening.
6. **Separate signal latency from order latency.** Model one-bar signal staleness explicitly in the strategy adapter in addition to the existing order-insert latency stress case.
7. **Add alert delivery without committed credentials.** If alerting is needed, configure GitHub Actions notifications or another external secret manager; never commit Telegram/chat tokens.
