# Hostile Statistical Auditor Report

Generated: `2026-12-16T00:40:39Z`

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
    "signals_v2": "C:\\Users\\Administrator\\repos\\Loopagent\\03_auditor_skfolio\\data\\upstream\\session-1-autoresearch-vector\\signals_v2.parquet",
    "ml_signals_v2": "C:\\Users\\Administrator\\repos\\Loopagent\\03_auditor_skfolio\\data\\upstream\\session-2-qlib-rd-loop\\ml_signals_v2.parquet",
    "experiments": "C:\\Users\\Administrator\\repos\\Loopagent\\03_auditor_skfolio\\data\\upstream\\session-1-autoresearch-vector\\EXPERIMENTS.jsonl"
  },
  "signal_adapters": [
    {
      "label": "signals_v1",
      "status": "loaded",
      "path": "C:\\Users\\Administrator\\repos\\Loopagent\\03_auditor_skfolio\\data\\upstream\\session-1-autoresearch-vector\\signals_v1.parquet",
      "rows": "2996",
      "assets": "SPY,QQQ,IWM,DIA,EFA,EEM,TLT,IEF,LQD,HYG,GLD,SLV,XLF,XLE,XLK,BTC-USD,ETH-USD,SOL-USD,XRP-USD,DOGE-USD"
    },
    {
      "label": "signals_v2",
      "status": "loaded",
      "path": "C:\\Users\\Administrator\\repos\\Loopagent\\03_auditor_skfolio\\data\\upstream\\session-1-autoresearch-vector\\signals_v2.parquet",
      "rows": "2996",
      "assets": "SPY,QQQ,IWM,DIA,EFA,EEM,TLT,IEF,LQD,HYG,GLD,SLV,XLF,XLE,XLK,BTC-USD,ETH-USD,SOL-USD,XRP-USD,DOGE-USD"
    },
    {
      "label": "ml_signals_v2",
      "status": "loaded",
      "path": "C:\\Users\\Administrator\\repos\\Loopagent\\03_auditor_skfolio\\data\\upstream\\session-2-qlib-rd-loop\\ml_signals_v2.parquet",
      "rows": "1231",
      "assets": "AAPL,ABBV,ABT,AMD,AMZN,AVGO,BAC,COST,CSCO,CVX,DIA,EEM,EFA,GLD,GOOGL,HD,HYG,IEF,IVV,IWD,IWF,IWM,JPM,KO,LLY,LQD,MA,MCD,META,MRK,MSFT,NFLX,NVDA,ORCL,PEP,PFE,PG,QQQ,RSP,SCHD,SLV,SPY,TLT,TMO,UNH,VOO,VTI,VTV,VUG,WMT,XBI,XLE,XLF,XLI,XLK,XLP,XLU,XLV,XLY,XOM"
    }
  ],
  "n_trials_exact": 41,
  "experiments_candidates": [
    "C:\\Users\\Administrator\\repos\\Loopagent\\EXPERIMENTS.jsonl",
    "C:\\Users\\Administrator\\repos\\Loopagent\\03_auditor_skfolio\\data\\upstream\\main\\EXPERIMENTS.jsonl",
    "C:\\Users\\Administrator\\repos\\Loopagent\\03_auditor_skfolio\\data\\upstream\\session-1-autoresearch-vector\\EXPERIMENTS.jsonl",
    "C:\\Users\\Administrator\\repos\\Loopagent\\03_auditor_skfolio\\data\\upstream\\session-2-qlib-rd-loop\\EXPERIMENTS.jsonl",
    "C:\\Users\\Administrator\\repos\\Loopagent\\03_auditor_skfolio\\data\\upstream\\session-3-auditor-skfolio\\EXPERIMENTS.jsonl",
    "C:\\Users\\Administrator\\repos\\Loopagent\\03_auditor_skfolio\\data\\upstream\\session-4-nautilus-orchestrator\\EXPERIMENTS.jsonl"
  ],
  "selected_experiments_path": "C:\\Users\\Administrator\\repos\\Loopagent\\03_auditor_skfolio\\data\\upstream\\session-1-autoresearch-vector\\EXPERIMENTS.jsonl",
  "materialized_branch_artifacts": [
    "C:\\Users\\Administrator\\repos\\Loopagent\\03_auditor_skfolio\\data\\upstream\\session-2-qlib-rd-loop\\ml_signals_v2.parquet",
    "C:\\Users\\Administrator\\repos\\Loopagent\\03_auditor_skfolio\\data\\upstream\\session-2-qlib-rd-loop\\EXPERIMENTS.jsonl",
    "C:\\Users\\Administrator\\repos\\Loopagent\\03_auditor_skfolio\\data\\upstream\\session-4-nautilus-orchestrator\\EXPERIMENTS.jsonl",
    "C:\\Users\\Administrator\\repos\\Loopagent\\03_auditor_skfolio\\data\\upstream\\session-1-autoresearch-vector\\signals_v1.parquet",
    "C:\\Users\\Administrator\\repos\\Loopagent\\03_auditor_skfolio\\data\\upstream\\session-1-autoresearch-vector\\signals_v2.parquet",
    "C:\\Users\\Administrator\\repos\\Loopagent\\03_auditor_skfolio\\data\\upstream\\session-1-autoresearch-vector\\strategy_candidate.py",
    "C:\\Users\\Administrator\\repos\\Loopagent\\03_auditor_skfolio\\data\\upstream\\session-1-autoresearch-vector\\EXPERIMENTS.jsonl",
    "C:\\Users\\Administrator\\repos\\Loopagent\\03_auditor_skfolio\\data\\upstream\\session-3-auditor-skfolio\\EXPERIMENTS.jsonl",
    "C:\\Users\\Administrator\\repos\\Loopagent\\03_auditor_skfolio\\data\\upstream\\main\\EXPERIMENTS.jsonl"
  ],
  "harness_rows": 2250,
  "harness_assets": [
    "GLD",
    "IEF",
    "QQQ",
    "SHY",
    "SPY",
    "TLT"
  ],
  "upstream_audit_enabled": true,
  "selected_session1_signal": "C:\\Users\\Administrator\\repos\\Loopagent\\03_auditor_skfolio\\data\\upstream\\session-1-autoresearch-vector\\signals_v2.parquet",
  "overfit_track": {
    "mode": "upstream_session1_signals",
    "signal_meta": {
      "path": "C:\\Users\\Administrator\\repos\\Loopagent\\03_auditor_skfolio\\data\\upstream\\session-1-autoresearch-vector\\signals_v2.parquet",
      "rows": "2996",
      "assets": "SPY,QQQ,IWM,DIA,EFA,EEM,TLT,IEF,LQD,HYG,GLD,SLV,XLF,XLE,XLK,BTC-USD,ETH-USD,SOL-USD,XRP-USD,DOGE-USD"
    },
    "market_data_provenance": "asset-yfinance",
    "trial_count_with_params": 41,
    "trial_variants_reconstructed": 41,
    "generation_errors": {},
    "selection_window_end": "2024-11-30",
    "locked_holdout_start": "2024-12-01",
    "locked_holdout_rows": 501,
    "cost_model": "10 bps ETF / 20 bps crypto one-way independent close-close approximation",
    "reviewed_candidate_sha256": "d55c17757ee256d3a3e1b75b2ead2e249ddf2f302079c03c925f1b8218b4277a"
  }
}
```

## Track B — overfit gate

| Metric | Value | Threshold | Verdict |
|---|---:|---:|---|
| Deflated Sharpe Ratio | 0.9139 | >= 0.950 | FAIL |
| Probability of Backtest Overfitting | 0.2857 | <= 0.300 | PASS |
| OOS/IS Sharpe retention | -37.11% | >= 50% | FAIL |
| Random-entry null percentile | 1.20% | diagnostic | INFO |
| Random-entry null p95 Sharpe | 0.405 | diagnostic | INFO |

### PBO split details

|   split | best_in_sample   |   in_sample_sharpe |   oos_sharpe |   oos_relative_rank |     logit | overfit_failure   |
|--------:|:-----------------|-------------------:|-------------:|--------------------:|----------:|:------------------|
|       0 | v1-trial-021     |            1.37053 |     0.995805 |            0.261905 | -1.03609  | True              |
|       1 | v1-trial-011     |            1.43742 |     1.43099  |            0.952381 |  2.99573  | False             |
|       2 | v1-trial-011     |            1.71404 |     0.198204 |            0.880952 |  2.00148  | False             |
|       3 | v1-trial-011     |            1.30677 |     1.94416  |            0.952381 |  2.99573  | False             |
|       4 | v1-trial-021     |            1.54078 |     0.240275 |            0.380952 | -0.485508 | True              |
|       5 | v1-trial-011     |            1.80995 |    -0.245684 |            0.785714 |  1.29928  | False             |
|       6 | v1-trial-011     |            1.34791 |     1.76764  |            0.97619  |  3.71357  | False             |
|       7 | v1-trial-011     |            1.14501 |     2.18259  |            0.97619  |  3.71357  | False             |
|       8 | v1-trial-029     |            1.4723  |     0.780367 |            0.190476 | -1.44692  | True              |
|       9 | v1-trial-011     |            1.01463 |     2.60302  |            0.952381 |  2.99573  | False             |
|      10 | v1-trial-021     |            1.36923 |     1.09075  |            0.428571 | -0.287682 | True              |
|      11 | v1-trial-011     |            1.57237 |     1.13052  |            0.928571 |  2.56495  | False             |
|      12 | v1-trial-011     |            1.05586 |     2.44907  |            0.97619  |  3.71357  | False             |
|      13 | v1-trial-011     |            1.60917 |     0.901012 |            0.690476 |  0.802346 | False             |
|      14 | v1-trial-011     |            1.14279 |     2.16082  |            0.928571 |  2.56495  | False             |
|      15 | v1-trial-011     |            1.39491 |     1.56819  |            0.97619  |  3.71357  | False             |
|      16 | v1-trial-011     |            1.69701 |     0.651136 |            0.666667 |  0.693147 | False             |
|      17 | v1-trial-011     |            1.18791 |     2.03327  |            0.785714 |  1.29928  | False             |
|      18 | v1-trial-011     |            1.4747  |     1.32511  |            0.666667 |  0.693147 | False             |
|      19 | v1-trial-011     |            1.6811  |     0.527636 |            0.97619  |  3.71357  | False             |
|      20 | v1-trial-011     |            1.9607  |    -0.776418 |            0.309524 | -0.802346 | True              |
|      21 | v1-trial-011     |            1.4998  |     1.21066  |            0.428571 | -0.287682 | True              |
|      22 | v1-trial-011     |            1.25839 |     2.01726  |            0.97619  |  3.71357  | False             |
|      23 | v1-trial-011     |            1.55849 |     1.08606  |            0.214286 | -1.29928  | True              |
|      24 | v1-trial-011     |            1.04561 |     2.43241  |            0.952381 |  2.99573  | False             |
|      25 | v1-trial-011     |            1.77872 |     0.199972 |            0.809524 |  1.44692  | False             |
|      26 | v1-trial-011     |            1.3016  |     1.86737  |            0.97619  |  3.71357  | False             |
|      27 | v1-trial-011     |            1.60336 |     0.977944 |            0.309524 | -0.802346 | True              |

## Track C — allocator and tail-risk loop

| allocator                    | passed   |   sharpe |   annualized_volatility |   max_drawdown |     cvar_95 |   crisis_2020_sharpe |   crisis_2022_sharpe |   synthetic_factor_shock_cvar_95 |   turnover_annualized |   net_sharpe_after_cost | diagnostics                                                 |
|:-----------------------------|:---------|---------:|------------------------:|---------------:|------------:|---------------------:|---------------------:|---------------------------------:|----------------------:|------------------------:|:------------------------------------------------------------|
| inverse_volatility           | True     |  1.28198 |               0.0325372 |     -0.0683304 | -0.00473913 |              1.95356 |             -2.19478 |                      -0.00484902 |              0.901472 |                 1.28198 | crisis regime weakness: 2020 Sharpe 1.95, 2022 Sharpe -2.19 |
| distributionally_robust_cvar | True     |  1.06105 |               0.0783483 |     -0.137352  | -0.012013   |              0.66012 |             -1.7806  |                       0          |              0.765304 |                 1.06105 | crisis regime weakness: 2020 Sharpe 0.66, 2022 Sharpe -1.78 |
| hierarchical_risk_parity     | True     |  1.66607 |               0.0163965 |     -0.0162607 | -0.00235131 |              4.57956 |              0       |                      -0.00240164 |              0.567067 |                 1.66607 | none                                                        |
| nested_clusters_cvar         | True     |  1.95367 |               0.0130231 |     -0.0132205 | -0.00185249 |              2.86262 |              0       |                      -0.0017867  |              0.652752 |                 1.95367 | none                                                        |

## skfolio primitives exercised

- `CombinatorialPurgedCV` with purging and embargoing for CPCV/PBO and allocator recombined-path diagnostics
- `WalkForward` for causal IS/OOS retention measurement
- `InverseVolatility`, `HierarchicalRiskParity`, `NestedClustersOptimization`, and `DistributionallyRobustCVaR` allocation loops
- `MeanRisk` with `RiskMeasure.CVAR` as the NCO inner estimator
- `SyntheticData` vine-copula sampling plus deterministic common-factor shock stress tests

## Rejection feedback policy

Every rejection is appended to `NEXT_HYPOTHESES.md` and summarized in `STATE.md`. Future loops must address the exact root cause before adding complexity or increasing trial count.
