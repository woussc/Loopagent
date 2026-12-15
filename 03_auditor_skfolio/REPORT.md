# Hostile Statistical Auditor Report

Generated: `2026-12-15T17:04:05Z`

## Executive verdict

- Leakage red-team: **PASS**
- Multiple-testing gate: **FAIL**
- Approved strategies: **0**

## Artifact discovery

```json
{
  "price_provenance": "public-etf-yfinance",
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
    "market_data_provenance": "asset-yfinance",
    "trial_count_with_params": 31,
    "trial_variants_reconstructed": 31,
    "generation_errors": {},
    "selection_window_end": "2024-11-30",
    "locked_holdout_start": "2024-12-01",
    "locked_holdout_rows": 501,
    "cost_model": "10 bps ETF / 20 bps crypto one-way independent close-close approximation",
    "reviewed_candidate_sha256": "c01ab587509c3ded7c8614c98cd8274b29c8739742c96ab7b9c30e3ee48bcae6"
  }
}
```

## Track B — overfit gate

| Metric | Value | Threshold | Verdict |
|---|---:|---:|---|
| Deflated Sharpe Ratio | 0.9725 | >= 0.950 | PASS |
| Probability of Backtest Overfitting | 0.2143 | <= 0.300 | PASS |
| OOS/IS Sharpe retention | -19.52% | >= 50% | FAIL |
| Random-entry null percentile | 0.00% | diagnostic | INFO |
| Random-entry null p95 Sharpe | 1.188 | diagnostic | INFO |

### PBO split details

|   split | best_in_sample   |   in_sample_sharpe |   oos_sharpe |   oos_relative_rank |     logit | overfit_failure   |
|--------:|:-----------------|-------------------:|-------------:|--------------------:|----------:|:------------------|
|       0 | v1-trial-021     |            1.44804 |     0.995805 |             0.25    | -1.09861  | True              |
|       1 | v1-trial-011     |            1.50755 |     1.59157  |             0.875   |  1.94591  | False             |
|       2 | v1-trial-011     |            1.82016 |     0.1982   |             0.84375 |  1.6864   | False             |
|       3 | v1-trial-011     |            1.34903 |     2.0918   |             0.90625 |  2.26868  | False             |
|       4 | v1-trial-011     |            1.64333 |     1.17319  |             0.8125  |  1.46634  | False             |
|       5 | v1-trial-011     |            1.91382 |    -0.245682 |             0.71875 |  0.93827  | False             |
|       6 | v1-trial-011     |            1.46441 |     1.76764  |             0.96875 |  3.43399  | False             |
|       7 | v1-trial-011     |            1.22784 |     2.32502  |             0.9375  |  2.70805  | False             |
|       8 | v1-trial-011     |            1.58346 |     1.36283  |             0.96875 |  3.43399  | False             |
|       9 | v1-trial-025     |            1.06934 |     2.06013  |             0.34375 | -0.646627 | True              |
|      10 | v1-trial-021     |            1.45158 |     1.09075  |             0.3125  | -0.788457 | True              |
|      11 | v1-trial-011     |            1.68616 |     1.13052  |             0.90625 |  2.26868  | False             |
|      12 | v1-trial-011     |            1.18699 |     2.44907  |             0.96875 |  3.43399  | False             |
|      13 | v1-trial-011     |            1.67345 |     1.00587  |             0.5625  |  0.251314 | False             |
|      14 | v1-trial-011     |            1.14279 |     2.43787  |             0.90625 |  2.26868  | False             |
|      15 | v1-trial-011     |            1.46736 |     1.7066   |             0.875   |  1.94591  | False             |
|      16 | v1-trial-011     |            1.75862 |     0.748404 |             0.4375  | -0.251314 | True              |
|      17 | v1-trial-011     |            1.26985 |     2.1632   |             0.59375 |  0.37949  | False             |
|      18 | v1-trial-011     |            1.52251 |     1.53738  |             0.75    |  1.09861  | False             |
|      19 | v1-trial-011     |            1.79066 |     0.52763  |             0.96875 |  3.43399  | False             |
|      20 | v1-trial-011     |            2.06481 |    -0.776419 |             0.40625 | -0.37949  | True              |
|      21 | v1-trial-011     |            1.6169  |     1.21066  |             0.53125 |  0.125163 | False             |
|      22 | v1-trial-011     |            1.30237 |     2.16622  |             0.9375  |  2.70805  | False             |
|      23 | v1-trial-011     |            1.60687 |     1.32609  |             0.71875 |  0.93827  | False             |
|      24 | v1-trial-011     |            1.08954 |     2.55534  |             0.9375  |  2.70805  | False             |
|      25 | v1-trial-011     |            1.88535 |     0.199973 |             0.75    |  1.09861  | False             |
|      26 | v1-trial-011     |            1.42277 |     1.86737  |             0.96875 |  3.43399  | False             |
|      27 | v1-trial-011     |            1.71671 |     0.977944 |             0.40625 | -0.37949  | True              |

## Track C — allocator and tail-risk loop

| allocator                    | passed   |   sharpe |   annualized_volatility |   max_drawdown |     cvar_95 |   crisis_2020_sharpe |   crisis_2022_sharpe |   synthetic_factor_shock_cvar_95 |   turnover_annualized |   net_sharpe_after_cost | diagnostics                                                 |
|:-----------------------------|:---------|---------:|------------------------:|---------------:|------------:|---------------------:|---------------------:|---------------------------------:|----------------------:|------------------------:|:------------------------------------------------------------|
| inverse_volatility           | True     |  1.28269 |               0.0325452 |     -0.0683315 | -0.00473913 |             1.9536   |             -2.19487 |                      -0.00484613 |              0.90193  |                 1.28269 | crisis regime weakness: 2020 Sharpe 1.95, 2022 Sharpe -2.19 |
| distributionally_robust_cvar | True     |  1.06131 |               0.0783679 |     -0.137352  | -0.012013   |             0.660114 |             -1.7806  |                       0          |              0.765688 |                 1.06131 | crisis regime weakness: 2020 Sharpe 0.66, 2022 Sharpe -1.78 |
| hierarchical_risk_parity     | True     |  1.66206 |               0.0163997 |     -0.016261  | -0.0023513  |             4.57944  |              0       |                      -0.00239946 |              0.56735  |                 1.66206 | none                                                        |
| nested_clusters_cvar         | True     |  1.94866 |               0.0130252 |     -0.0132212 | -0.00185252 |             2.86264  |              0       |                      -0.00178807 |              0.653003 |                 1.94866 | none                                                        |

## skfolio primitives exercised

- `CombinatorialPurgedCV` with purging and embargoing for CPCV/PBO and allocator recombined-path diagnostics
- `WalkForward` for causal IS/OOS retention measurement
- `InverseVolatility`, `HierarchicalRiskParity`, `NestedClustersOptimization`, and `DistributionallyRobustCVaR` allocation loops
- `MeanRisk` with `RiskMeasure.CVAR` as the NCO inner estimator
- `SyntheticData` vine-copula sampling plus deterministic common-factor shock stress tests

## Rejection feedback policy

Every rejection is appended to `NEXT_HYPOTHESES.md` and summarized in `STATE.md`. Future loops must address the exact root cause before adding complexity or increasing trial count.
