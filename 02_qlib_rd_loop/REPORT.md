# Qlib RD-Agent-Style Autonomous Factor-Mining Report

## Method

- Data: public adjusted daily OHLCV ingested directly into Qlib binary format; no official Qlib demo dataset.
- Reference architecture: alternating hypothesis/proposal, implementation, validation measurement, audit feedback, and iterative evolution patterned after RD-Agent(Q).
- Baseline: Qlib `Alpha158` features with CPU tabular LightGBM and Ridge; final validation signals use annual expanding walk-forward refits, then one pre-holdout refit after feature selection is frozen.
- Factor evaluation: validation-only cross-sectional RankIC, ICIR, rank turnover, coverage, leakage scan, and maximum Spearman correlation with already accepted factors.
- Locked holdout is evaluated exactly once after model selection, using Qlib `TopkDropoutStrategy` with 10 bps cost on open and close.

## Temporal splits

| split | start | end | use |
|---|---:|---:|---|
| train | 2015-01-01 | 2021-12-31 | model fitting |
| validation | 2022-01-01 | 2024-11-30 | factor audit, early stopping, permutation pruning |
| locked holdout | 2024-12-01 | 2026-12-01 | one final evaluation |

## Alpha158 baseline

| model | validation RankIC | validation ICIR | observations |
|---|---:|---:|---:|
| ridge | 0.0094 | 0.0389 | 43920 |
| lightgbm | 0.0133 | 0.0622 | 43920 |
| ensemble | 0.0112 | 0.0460 | 43920 |

## Evolution rounds

| round | trials | kept | rejected | mean abs RankIC |
|---:|---:|---:|---:|---:|
| 1 | 10 | 0 | 10 | 0.0056 |
| 2 | 10 | 0 | 10 | 0.0051 |
| 3 | 10 | 0 | 10 | 0.0070 |
| 4 | 10 | 0 | 10 | 0.0053 |
| 5 | 10 | 0 | 10 | 0.0059 |

## Kept factor leaderboard

| factor | family | RankIC | ICIR | turnover | max corr |
|---|---|---:|---:|---:|---:|

No candidate survived all mandated audit gates; consequently no evolved factor was added to the final model.

### Strongest rejected candidates

| factor | round | RankIC | oriented ICIR | primary rejection |
|---|---:|---:|---:|---|
| `overnight_intraday_spread_10` | 1 | 0.0196 | 0.0709 | abs_rank_ic<=0.02 |
| `momentum_120` | 3 | 0.0180 | 0.0556 | abs_rank_ic<=0.02 |
| `intraday_pressure_10` | 5 | 0.0145 | 0.0479 | abs_rank_ic<=0.02 |
| `volume_shock_20_60` | 2 | -0.0121 | 0.0712 | abs_rank_ic<=0.02 |
| `range_pct_20` | 2 | 0.0120 | 0.0439 | abs_rank_ic<=0.02 |
| `path_smoothness_20` | 3 | 0.0118 | 0.0512 | abs_rank_ic<=0.02 |
| `parkinson_vol_20` | 2 | 0.0109 | 0.0401 | abs_rank_ic<=0.02 |
| `realized_vol_20` | 1 | 0.0101 | 0.0337 | abs_rank_ic<=0.02 |
| `overnight_share_20` | 5 | 0.0095 | 0.0414 | abs_rank_ic<=0.02 |
| `vol_scaled_volume_shock` | 5 | -0.0093 | 0.0324 | abs_rank_ic<=0.02 |

## Final model and locked holdout

- Input features after permutation pruning: 48 of 158
- Kept evolved factors available to the model: 0
- Walk-forward validation ensemble RankIC: 0.0130
- Holdout ensemble RankIC: 0.0126
- Holdout net annualized return: 0.1114
- Holdout net total return: 0.2332 vs benchmark 0.2444
- Holdout net Sharpe: 0.5570
- Holdout max drawdown: -0.2083
- Holdout turnover-cost model: open_cost=0.001, close_cost=0.001
- Qlib terminal-step execution: requested end 2026-12-01, final simulator step 2026-11-30 so the terminal interval ends on the requested date.

## Leakage and reproducibility controls

- Factor expressions are statically rejected if they contain negative `Ref` lags or forward-fill tokens.
- Rolling factors use a pre-validation burn-in window; rows with non-finite values are dropped, never forward-filled.
- Redundancy is controlled with Spearman correlation against previously accepted factors.
- Every kept and rejected trial is logged in `EXPERIMENTS.jsonl`; rejected scratch parquet artifacts are deleted after auditing.
