# Qlib RD-Agent-Style Autonomous Factor-Mining Report

## Method

- Data: public adjusted daily OHLCV ingested directly into Qlib binary format; no official Qlib demo dataset.
- Reference architecture: alternating hypothesis/proposal, implementation, validation measurement, audit feedback, and iterative evolution patterned after RD-Agent(Q).
- Baseline: Qlib `Alpha158` features with CPU tabular LightGBM and Ridge; final validation signals use annual expanding walk-forward refits, then one pre-holdout refit after feature selection is frozen.
- Factor evaluation: validation-only cross-sectional RankIC, ICIR, rank turnover, coverage, leakage scan, and maximum Spearman correlation with already accepted factors.
- The original flawed holdout run is retained as invalidated audit evidence; the user-authorized corrected superseding holdout is evaluated once after model selection, using Qlib `TopkDropoutStrategy` with 10 bps cost on open and close.

## Temporal splits

| split | start | end | use |
|---|---:|---:|---|
| train | 2015-01-01 | 2021-12-31 | model fitting |
| validation | 2022-01-01 | 2024-11-26 | factor audit, early stopping, permutation pruning (purged end) |
| locked holdout | 2024-12-01 | 2026-12-01 | one corrected final evaluation |

## Alpha158 baseline

| model | validation RankIC | validation ICIR | observations |
|---|---:|---:|---:|
| ridge | 0.0086 | 0.0357 | 43800 |
| lightgbm | 0.0130 | 0.0609 | 43800 |
| ensemble | 0.0104 | 0.0431 | 43800 |

## Evolution rounds

| round | trials | kept | rejected | mean abs RankIC |
|---:|---:|---:|---:|---:|
| 1 | 10 | 0 | 10 | 0.0055 |
| 2 | 10 | 0 | 10 | 0.0052 |
| 3 | 10 | 0 | 10 | 0.0070 |
| 4 | 10 | 0 | 10 | 0.0050 |
| 5 | 10 | 0 | 10 | 0.0058 |

## Kept factor leaderboard

| factor | family | RankIC | ICIR | turnover | max corr |
|---|---|---:|---:|---:|---:|

No candidate survived all mandated audit gates; consequently no evolved factor was added to the final model.

### Strongest rejected candidates

| factor | round | RankIC | oriented ICIR | primary rejection |
|---|---:|---:|---:|---|
| `overnight_intraday_spread_10` | 1 | 0.0193 | 0.0696 | abs_rank_ic<=0.02 |
| `momentum_120` | 3 | 0.0184 | 0.0567 | abs_rank_ic<=0.02 |
| `intraday_pressure_10` | 5 | 0.0137 | 0.0450 | abs_rank_ic<=0.02 |
| `path_smoothness_20` | 3 | 0.0124 | 0.0536 | abs_rank_ic<=0.02 |
| `volume_shock_20_60` | 2 | -0.0116 | 0.0687 | abs_rank_ic<=0.02 |
| `range_pct_20` | 2 | 0.0115 | 0.0420 | abs_rank_ic<=0.02 |
| `overnight_share_20` | 5 | 0.0104 | 0.0453 | abs_rank_ic<=0.02 |
| `parkinson_vol_20` | 2 | 0.0104 | 0.0383 | abs_rank_ic<=0.02 |
| `realized_vol_20` | 1 | 0.0098 | 0.0328 | abs_rank_ic<=0.02 |
| `vol_scaled_volume_shock` | 5 | -0.0090 | 0.0313 | abs_rank_ic<=0.02 |

## Final model and locked holdout

- Input features after permutation pruning: 39 of 158
- Kept evolved factors available to the model: 0
- Walk-forward validation ensemble RankIC: 0.0162
- Validation net Sharpe: 0.4796
- Holdout ensemble RankIC: 0.0098
- Holdout net annualized return: 0.1258
- Holdout net total return: 0.2658 vs benchmark 0.2548
- Holdout net Sharpe: 0.6211
- Holdout max drawdown: -0.2092
- Holdout turnover-cost model: open_cost=0.001, close_cost=0.001
- Qlib terminal-step execution: requested end 2026-12-01, final simulator session 2026-12-01, terminal interval ending 2026-12-02.
- Strict temporal purge: validation decision rows end 2024-11-26 so two-session labels never overlap locked holdout.

### Post-holdout validation-only remediation

These iterations were run only because the corrected holdout met the predeclared degradation trigger. They are hypotheses for the next research loop and did not alter the corrected locked-holdout evaluation.

| iteration | variant | features | validation RankIC | validation net Sharpe |
|---:|---|---:|---:|---:|
| 1 | `top30_pruning_stronger_regularization` | 30 | 0.0120 | 0.5604 |
| 2 | `top20_pruning_conservative_balanced_ensemble` | 20 | 0.0142 | 0.6148 |

## Leakage and reproducibility controls

- Factor expressions are statically rejected if they contain negative `Ref` lags or forward-fill tokens.
- Validation decision rows are purged by the full two-session forward-label horizon before locked holdout, and final pre-holdout fitting uses the same purge cutoff.
- Annual walk-forward validation refits embargo the two decision rows whose forward labels would cross each prediction-year cutoff.
- Terminal rows with current features but unavailable future labels are retained for inference while excluded from fitting and label-based metrics.
- Rolling factors use a pre-validation burn-in window; rows with non-finite values are dropped, never forward-filled.
- Redundancy is controlled with Spearman correlation against previously accepted factors.
- Every kept and rejected trial is logged in `EXPERIMENTS.jsonl`; rejected scratch parquet artifacts are deleted after auditing.
