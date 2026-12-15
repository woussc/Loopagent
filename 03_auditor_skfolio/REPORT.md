# Hostile Statistical Auditor Report

Generated: `2026-12-15T16:45:48Z`

## Executive verdict

- Leakage red-team: **PASS**
- Multiple-testing gate: **FAIL**
- Approved strategies: **0**

## Artifact discovery

```json
{
  "price_provenance": "public-etf-cache",
  "artifact_discovery": {
    "signals_v1": "C:\\Users\\Administrator\\repos\\Loopagent\\03_auditor_skfolio\\data\\upstream\\session-1-autoresearch-vector\\signals_v1.parquet",
    "ml_signals_v2": null,
    "experiments": "C:\\Users\\Administrator\\repos\\Loopagent\\03_auditor_skfolio\\data\\upstream\\session-1-autoresearch-vector\\EXPERIMENTS.jsonl"
  },
  "signal_adapters": [
    {
      "label": "signals_v1",
      "status": "loaded",
      "path": "C:\\Users\\Administrator\\repos\\Loopagent\\03_auditor_skfolio\\data\\upstream\\session-1-autoresearch-vector\\signals_v1.parquet",
      "rows": "2996",
      "assets": "SPY,QQQ,IWM,DIA,EFA,EEM,TLT,IEF,LQD,HYG,GLD,SLV,XLF,XLE,XLK,BTC-USD,ETH-USD,SOL-USD,XRP-USD,DOGE-USD"
    }
  ],
  "n_trials_exact": 31,
  "experiments_candidates": [
    "C:\\Users\\Administrator\\repos\\Loopagent\\EXPERIMENTS.jsonl",
    "C:\\Users\\Administrator\\repos\\Loopagent\\03_auditor_skfolio\\data\\upstream\\session-1-autoresearch-vector\\EXPERIMENTS.jsonl",
    "C:\\Users\\Administrator\\repos\\Loopagent\\03_auditor_skfolio\\data\\upstream\\session-2-qlib-rd-loop\\EXPERIMENTS.jsonl"
  ],
  "selected_experiments_path": "C:\\Users\\Administrator\\repos\\Loopagent\\03_auditor_skfolio\\data\\upstream\\session-1-autoresearch-vector\\EXPERIMENTS.jsonl",
  "materialized_branch_artifacts": [
    "C:\\Users\\Administrator\\repos\\Loopagent\\03_auditor_skfolio\\data\\upstream\\session-1-autoresearch-vector\\signals_v1.parquet",
    "C:\\Users\\Administrator\\repos\\Loopagent\\03_auditor_skfolio\\data\\upstream\\session-1-autoresearch-vector\\strategy_candidate.py",
    "C:\\Users\\Administrator\\repos\\Loopagent\\03_auditor_skfolio\\data\\upstream\\session-1-autoresearch-vector\\EXPERIMENTS.jsonl",
    "C:\\Users\\Administrator\\repos\\Loopagent\\03_auditor_skfolio\\data\\upstream\\session-2-qlib-rd-loop\\EXPERIMENTS.jsonl"
  ],
  "harness_rows": 2249,
  "harness_assets": [
    "GLD",
    "IEF",
    "QQQ",
    "SHY",
    "SPY",
    "TLT"
  ],
  "upstream_audit_enabled": true,
  "overfit_track": {
    "mode": "upstream_session1_signals",
    "signal_meta": {
      "path": "C:\\Users\\Administrator\\repos\\Loopagent\\03_auditor_skfolio\\data\\upstream\\session-1-autoresearch-vector\\signals_v1.parquet",
      "rows": "2996",
      "assets": "SPY,QQQ,IWM,DIA,EFA,EEM,TLT,IEF,LQD,HYG,GLD,SLV,XLF,XLE,XLK,BTC-USD,ETH-USD,SOL-USD,XRP-USD,DOGE-USD"
    },
    "market_data_provenance": "asset-cache",
    "trial_count_with_params": 31,
    "trial_variants_reconstructed": 31,
    "generation_errors": {},
    "selection_window_end": "2024-11-30",
    "locked_holdout_start": "2024-12-01",
    "locked_holdout_rows": 501,
    "cost_model": "10 bps ETF / 20 bps crypto one-way independent close-close approximation"
  }
}
```

## Track B — overfit gate

| Metric | Value | Threshold | Verdict |
|---|---:|---:|---|
| Deflated Sharpe Ratio | 0.9725 | >= 0.950 | PASS |
| Probability of Backtest Overfitting | 0.0714 | <= 0.300 | PASS |
| OOS/IS Sharpe retention | -19.52% | >= 50% | FAIL |
| Random-entry null percentile | 0.00% | diagnostic | INFO |
| Random-entry null p95 Sharpe | 1.188 | diagnostic | INFO |

### PBO split details

|   split | best_in_sample   |   in_sample_sharpe |   oos_sharpe |   oos_relative_rank |     logit | overfit_failure   |
|--------:|:-----------------|-------------------:|-------------:|--------------------:|----------:|:------------------|
|       0 | v1-trial-011     |           1.00046  |     2.48618  |             0.84375 |  1.6864   | False             |
|       1 | v1-trial-011     |           1.55952  |     0.585381 |             0.96875 |  3.43399  | False             |
|       2 | v1-trial-011     |           1.33725  |     1.5035   |             0.875   |  1.94591  | False             |
|       3 | v1-trial-011     |           1.30417  |     1.84412  |             0.9375  |  2.70805  | False             |
|       4 | v1-trial-011     |           1.6105   |     0.57449  |             0.96875 |  3.43399  | False             |
|       5 | v1-trial-011     |           1.32937  |     1.62843  |             0.96875 |  3.43399  | False             |
|       6 | v1-trial-011     |           1.47758  |     1.21703  |             0.96875 |  3.43399  | False             |
|       7 | v1-trial-011     |           1.29433  |     1.75432  |             0.625   |  0.510826 | False             |
|       8 | v1-trial-011     |           0.966703 |     2.35903  |             0.875   |  1.94591  | False             |
|       9 | v1-trial-011     |           0.943969 |     2.69833  |             0.875   |  1.94591  | False             |
|      10 | v1-trial-011     |           1.28066  |     1.73564  |             0.96875 |  3.43399  | False             |
|      11 | v1-trial-011     |           0.963586 |     2.48621  |             0.96875 |  3.43399  | False             |
|      12 | v1-trial-011     |           1.12368  |     2.13135  |             0.96875 |  3.43399  | False             |
|      13 | v1-trial-011     |           1.56973  |     0.734456 |             0.46875 | -0.125163 | True              |
|      14 | v1-trial-011     |           1.48835  |     0.980188 |             0.75    |  1.09861  | False             |
|      15 | v1-trial-011     |           1.78869  |    -0.531896 |             0.375   | -0.510826 | True              |
|      16 | v1-trial-011     |           1.51763  |     0.826867 |             0.5     |  0        | False             |
|      17 | v1-trial-011     |           1.6652   |     0.400123 |             0.875   |  1.94591  | False             |
|      18 | v1-trial-011     |           1.26529  |     1.76866  |             0.90625 |  2.26868  | False             |
|      19 | v1-trial-011     |           1.58254  |     0.726191 |             0.65625 |  0.646627 | False             |
|      20 | v1-trial-011     |           1.2859   |     1.61333  |             0.90625 |  2.26868  | False             |
|      21 | v1-trial-011     |           1.44484  |     1.26543  |             0.90625 |  2.26868  | False             |
|      22 | v1-trial-011     |           1.52202  |     0.96576  |             0.90625 |  2.26868  | False             |
|      23 | v1-trial-011     |           1.25065  |     1.89329  |             0.96875 |  3.43399  | False             |
|      24 | v1-trial-011     |           1.40243  |     1.50551  |             0.96875 |  3.43399  | False             |
|      25 | v1-trial-011     |           1.58635  |     0.816672 |             0.84375 |  1.6864   | False             |
|      26 | v1-trial-011     |           1.71801  |     0.394826 |             0.96875 |  3.43399  | False             |
|      27 | v1-trial-011     |           1.42522  |     1.35749  |             0.96875 |  3.43399  | False             |

## Track C — allocator and tail-risk loop

| allocator                    | passed   |   sharpe |   annualized_volatility |   max_drawdown |     cvar_95 |   crisis_2020_sharpe |   crisis_2022_sharpe |   synthetic_factor_shock_cvar_95 |   turnover_annualized |   net_sharpe_after_cost | diagnostics                                                 |
|:-----------------------------|:---------|---------:|------------------------:|---------------:|------------:|---------------------:|---------------------:|---------------------------------:|----------------------:|------------------------:|:------------------------------------------------------------|
| inverse_volatility           | True     |  1.28926 |               0.0327919 |     -0.0685749 | -0.00474447 |             2.04333  |             -2.17197 |                      -0.00484612 |              0.879791 |                 1.28926 | crisis regime weakness: 2020 Sharpe 2.04, 2022 Sharpe -2.17 |
| distributionally_robust_cvar | True     |  1.06699 |               0.0794739 |     -0.137359  | -0.0121199  |             0.762782 |             -1.75079 |                       0          |              0.541258 |                 1.06699 | crisis regime weakness: 2020 Sharpe 0.76, 2022 Sharpe -1.75 |
| hierarchical_risk_parity     | True     |  1.66739 |               0.0163982 |     -0.0162343 | -0.00235106 |             4.67084  |              0       |                      -0.00239944 |              0.567531 |                 1.66739 | none                                                        |
| nested_clusters_cvar         | True     |  1.93522 |               0.0131394 |     -0.013219  | -0.001867   |             2.70837  |              0       |                      -0.00178805 |              0.655177 |                 1.93522 | none                                                        |

## skfolio primitives exercised

- `CombinatorialPurgedCV` with purging and embargoing for CPCV/PBO and allocator recombined-path diagnostics
- `WalkForward` for causal IS/OOS retention measurement
- `InverseVolatility`, `HierarchicalRiskParity`, `NestedClustersOptimization`, and `DistributionallyRobustCVaR` allocation loops
- `MeanRisk` with `RiskMeasure.CVAR` as the NCO inner estimator
- `SyntheticData` vine-copula sampling plus deterministic common-factor shock stress tests

## Rejection feedback policy

Every rejection is appended to `NEXT_HYPOTHESES.md` and summarized in `STATE.md`. Future loops must address the exact root cause before adding complexity or increasing trial count.
