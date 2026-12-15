# Qlib RD-Agent-Style Autonomous Factor-Mining Report

## Method

- Data: public adjusted daily OHLCV ingested directly into Qlib binary format; no official Qlib demo dataset.
- Reference architecture: alternating hypothesis/proposal, implementation, validation measurement, audit feedback, and iterative evolution patterned after RD-Agent(Q).
- Baseline: Qlib `Alpha158` features with CPU tabular LightGBM and Ridge.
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

| round | trials | kept | rejected | mean |RankIC| |
|---:|---:|---:|---:|---:|

## Kept factor leaderboard

| factor | family | RankIC | ICIR | turnover | max corr |
|---|---|---:|---:|---:|---:|

## Leakage and reproducibility controls

- Factor expressions are statically rejected if they contain negative `Ref` lags or forward-fill tokens.
- Rolling factors use a pre-validation burn-in window; rows with non-finite values are dropped, never forward-filled.
- Redundancy is controlled with Spearman correlation against previously accepted factors.
- Every kept and rejected trial is logged in `EXPERIMENTS.jsonl`; rejected scratch parquet artifacts are deleted after auditing.
