# Next hypotheses

Priority order for the next clean-context Loopagent session:

1. **Reduce execution decay without increasing turnover.** Test passive limit-order placement at or inside the close-derived spread versus the current market-order implementation. Compare fill rate, turnover, ending equity, and Sharpe decay across all three friction cases.
2. **Make the dead-band adaptive.** Replace the fixed 0.06 winner with volatility-scaled or turnover-scaled dead-bands. Require monotonic stress degradation and log every trial to `EXPERIMENTS.jsonl`.
3. **Use non-empty upstream approved strategies when available.** If a real `03_auditor_skfolio/results/approved_strategies.json` artifact appears, validate parameter mapping and compare it against the fallback rather than assuming it is superior.
4. **Strengthen the overfitting audit.** Replace the lightweight PBO proxy with a proper combinatorially symmetric cross-validation implementation or integrate a pinned skfolio-compatible implementation if dependency cost is acceptable.
5. **Expand risk-negative tests.** Add event-driven tests proving leverage and turnover caps cannot trap an existing position and that the daily-loss kill switch remains triggered after flattening.
6. **Separate signal latency from order latency.** Model one-bar signal staleness explicitly in the strategy adapter in addition to the existing order-insert latency stress case.
7. **Add alert delivery without committed credentials.** If alerting is needed, configure Devin Automation notifications or GitHub Actions notifications externally; never commit Telegram/chat tokens.
