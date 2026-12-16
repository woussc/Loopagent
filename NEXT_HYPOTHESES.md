# Next Hypotheses

The auditor appends structured, root-cause-oriented hypotheses here whenever a strategy is rejected. Entries are consumed by future Session 1 and Session 2 loops.

## 2026-12-16 validation-only remediation after corrected locked holdout (first pass superseded by annual-fold purge fix)

- Trigger: holdout_rank_ic<=0.02.
- These iterations are post-holdout diagnostics for the next research loop; they did not alter the corrected locked-holdout evaluation.
- Iteration 1 `top30_pruning_stronger_regularization`: features=30, validation RankIC=0.0111, validation net Sharpe=0.3998; hypothesis: A smaller positive-importance feature set plus stronger leaf, child-sample, and L2 constraints should reduce validation overfitting.
- Iteration 2 `top20_pruning_conservative_balanced_ensemble`: features=20, validation RankIC=0.0138, validation net Sharpe=0.6385; hypothesis: A still smaller feature set with a balanced Ridge/LightGBM ensemble should reduce variance from nonlinear interaction chasing.

## 2026-12-16 validation-only remediation after corrected locked holdout

- Trigger: holdout_rank_ic<=0.02.
- These iterations are post-holdout diagnostics for the next research loop; they did not alter the corrected locked-holdout evaluation.
- Iteration 1 `top30_pruning_stronger_regularization`: features=30, validation RankIC=0.0120, validation net Sharpe=0.5604; hypothesis: A smaller positive-importance feature set plus stronger leaf, child-sample, and L2 constraints should reduce validation overfitting.
- Iteration 2 `top20_pruning_conservative_balanced_ensemble`: features=20, validation RankIC=0.0142, validation net Sharpe=0.6148; hypothesis: A still smaller feature set with a balanced Ridge/LightGBM ensemble should reduce variance from nonlinear interaction chasing.
