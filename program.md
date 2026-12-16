# Loopagent Program

Loopagent is an autonomous quantitative research loop with four stages:

1. Generate or select the next research hypothesis from `NEXT_HYPOTHESES.md`.
2. Validate it with leakage-safe vectorized research and statistical audit gates.
3. Verify execution realism in NautilusTrader under 0-tick, 1-tick, and 2-tick delayed/2x-fee stress cases.
4. Append immutable evidence to `EXPERIMENTS.jsonl`, update `STATE.md`, test, push, and open or update a focused PR.

A strategy is considered passing only when all hard gates pass:

- Deflated Sharpe Ratio (DSR) >= 0.95
- Probability of Backtest Overfitting (PBO) <= 0.30
- The 2-tick delayed-fill Nautilus stress case completes with positive finite event-driven Sharpe and nonzero fills

The orchestrator must stop spawning new sessions once a strategy passes all gates or after more than 500 trials without such a pass. Research remains paper-only unless a future human decision explicitly changes that contract.
