# NautilusTrader Execution Stress Report

Generated: `2026-12-16T00:39:21.567770+00:00`
NautilusTrader: `2.0.0rc11` (paper-only, deterministic seed 734)
Summary: DSR `0.932888`, PBO `0.000000`, trials `9`

The inspected upstream `03_auditor_skfolio/results/approved_strategies.json` artifact has an empty `approved_strategies` array, so the verified fallback volatility-targeted long/cash momentum adapter was used.

| Stress case | Best dead-band | Event Sharpe | Sharpe decay | Turnover | Fills |
|---|---:|---:|---:|---:|---:|
| 0_tick_baseline | 0.06 | 2.205 | -0.021 | 5.04x | 48 |
| 1_tick_beyond_spread | 0.06 | 2.183 | 0.001 | 5.04x | 48 |
| 2_tick_delayed_2x_fee | 0.06 | 2.139 | 0.044 | 5.03x | 48 |

Execution iteration policy: deterministic market-order implementation, testing rebalance dead-bands of 0.00, 0.03, and 0.06; each trial is appended to `EXPERIMENTS.jsonl`. The best trial minimizes vectorized-to-event-driven Sharpe decay, with turnover as a tie-breaker.

Friction cases:
- `0_tick_baseline`: immediate fill, base maker/taker fees, zero additional ticks beyond spread.
- `1_tick_beyond_spread`: deterministic one-tick adverse liquidity beyond best bid/ask.
- `2_tick_delayed_2x_fee`: two adverse ticks, doubled maker/taker fee-model rates, and one bar of order-insert latency.

Risk controls are enforced before order submission and audited as JSONL: hard position cap, gross leverage cap, daily turnover budget, daily-loss kill switch with reduce-only flattening, and `PAPER_ONLY=True`.
