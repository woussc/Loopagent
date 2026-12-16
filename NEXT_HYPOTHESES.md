# Next Hypotheses

The auditor and autonomous loops append structured, root-cause-oriented hypotheses here. Entries are consumed by future upstream research, Qlib factor-mining, and execution loops.

## Qlib factor-model hypotheses

### 2026-12-16 validation-only remediation after corrected locked holdout (first pass superseded by annual-fold purge fix)

- Trigger: `holdout_rank_ic <= 0.02`.
- These iterations are post-holdout diagnostics for the next research loop; they did not alter the corrected locked-holdout evaluation.
- Iteration 1 `top30_pruning_stronger_regularization`: features=30, validation RankIC=0.0111, validation net Sharpe=0.3998; hypothesis: A smaller positive-importance feature set plus stronger leaf, child-sample, and L2 constraints should reduce validation overfitting.
- Iteration 2 `top20_pruning_conservative_balanced_ensemble`: features=20, validation RankIC=0.0138, validation net Sharpe=0.6385; hypothesis: A still smaller feature set with a balanced Ridge/LightGBM ensemble should reduce variance from nonlinear interaction chasing.

### 2026-12-16 validation-only remediation after corrected locked holdout

- Trigger: `holdout_rank_ic <= 0.02`.
- These iterations are post-holdout diagnostics for the next research loop; they did not alter the corrected locked-holdout evaluation.
- Iteration 1 `top30_pruning_stronger_regularization`: features=30, validation RankIC=0.0120, validation net Sharpe=0.5604; hypothesis: A smaller positive-importance feature set plus stronger leaf, child-sample, and L2 constraints should reduce validation overfitting.
- Iteration 2 `top20_pruning_conservative_balanced_ensemble`: features=20, validation RankIC=0.0142, validation net Sharpe=0.6148; hypothesis: A still smaller feature set with a balanced Ridge/LightGBM ensemble should reduce variance from nonlinear interaction chasing.

## Execution and orchestration hypotheses

Priority order for the next autonomous Loopagent iteration:

1. **Reduce execution decay without increasing turnover.** Test passive limit-order placement at or inside the close-derived spread versus the current market-order implementation. Compare fill rate, turnover, ending equity, and Sharpe decay across all three friction cases.
2. **Make the dead-band adaptive.** Replace the fixed 0.06 winner with volatility-scaled or turnover-scaled dead-bands. Require monotonic stress degradation and log every trial to `EXPERIMENTS.jsonl`.
3. **Use non-empty upstream approved strategies when available.** If a real `03_auditor_skfolio/results/approved_strategies.json` artifact appears, validate parameter mapping and compare it against the fallback rather than assuming it is superior.
4. **Strengthen the overfitting audit.** Replace the lightweight PBO proxy with a proper combinatorially symmetric cross-validation implementation or integrate a pinned skfolio-compatible implementation if dependency cost is acceptable.
5. **Expand risk-negative tests.** Add event-driven tests proving leverage and turnover caps cannot trap an existing position and that the daily-loss kill switch remains triggered after flattening.
6. **Separate signal latency from order latency.** Model one-bar signal staleness explicitly in the strategy adapter in addition to the existing order-insert latency stress case.
7. **Add alert delivery without committed credentials.** If alerting is needed, configure GitHub Actions notifications or another external secret manager; never commit Telegram/chat tokens.
