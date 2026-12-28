# Hostile Statistical Auditor Report

Generated: `2026-12-28T02:03:51Z`

## Executive verdict

- Leakage red-team: **PASS**
- Multiple-testing gate: **FAIL**
- Approved strategies: **0**

## Artifact discovery

```json
{
  "price_provenance": "public-etf-yfinance",
  "artifact_discovery": {
    "signals_v1": "/home/runner/work/Loopagent/Loopagent/03_auditor_skfolio/data/upstream/session-1-autoresearch-vector/signals_v1.parquet",
    "signals_v2": "/home/runner/work/Loopagent/Loopagent/03_auditor_skfolio/data/upstream/session-1-autoresearch-vector/signals_v2.parquet",
    "ml_signals_v2": "/home/runner/work/Loopagent/Loopagent/03_auditor_skfolio/data/upstream/session-2-qlib-rd-loop/ml_signals_v2.parquet",
    "experiments": "/home/runner/work/Loopagent/Loopagent/03_auditor_skfolio/data/upstream/main/EXPERIMENTS.jsonl"
  },
  "signal_adapters": [
    {
      "label": "signals_v1",
      "status": "loaded",
      "path": "/home/runner/work/Loopagent/Loopagent/03_auditor_skfolio/data/upstream/session-1-autoresearch-vector/signals_v1.parquet",
      "rows": "2996",
      "assets": "SPY,QQQ,IWM,DIA,EFA,EEM,TLT,IEF,LQD,HYG,GLD,SLV,XLF,XLE,XLK,BTC-USD,ETH-USD,SOL-USD,XRP-USD,DOGE-USD"
    },
    {
      "label": "signals_v2",
      "status": "loaded",
      "path": "/home/runner/work/Loopagent/Loopagent/03_auditor_skfolio/data/upstream/session-1-autoresearch-vector/signals_v2.parquet",
      "rows": "2996",
      "assets": "SPY,QQQ,IWM,DIA,EFA,EEM,TLT,IEF,LQD,HYG,GLD,SLV,XLF,XLE,XLK,BTC-USD,ETH-USD,SOL-USD,XRP-USD,DOGE-USD"
    },
    {
      "label": "ml_signals_v2",
      "status": "loaded",
      "path": "/home/runner/work/Loopagent/Loopagent/03_auditor_skfolio/data/upstream/session-2-qlib-rd-loop/ml_signals_v2.parquet",
      "rows": "1231",
      "assets": "AAPL,ABBV,ABT,AMD,AMZN,AVGO,BAC,COST,CSCO,CVX,DIA,EEM,EFA,GLD,GOOGL,HD,HYG,IEF,IVV,IWD,IWF,IWM,JPM,KO,LLY,LQD,MA,MCD,META,MRK,MSFT,NFLX,NVDA,ORCL,PEP,PFE,PG,QQQ,RSP,SCHD,SLV,SPY,TLT,TMO,UNH,VOO,VTI,VTV,VUG,WMT,XBI,XLE,XLF,XLI,XLK,XLP,XLU,XLV,XLY,XOM"
    }
  ],
  "n_trials_exact": 86,
  "experiments_candidates": [
    "/home/runner/work/Loopagent/Loopagent/EXPERIMENTS.jsonl",
    "/home/runner/work/Loopagent/Loopagent/03_auditor_skfolio/data/upstream/main/EXPERIMENTS.jsonl",
    "/home/runner/work/Loopagent/Loopagent/03_auditor_skfolio/data/upstream/session-1-autoresearch-vector/EXPERIMENTS.jsonl",
    "/home/runner/work/Loopagent/Loopagent/03_auditor_skfolio/data/upstream/session-2-qlib-rd-loop/EXPERIMENTS.jsonl"
  ],
  "selected_experiments_path": "/home/runner/work/Loopagent/Loopagent/03_auditor_skfolio/data/upstream/main/EXPERIMENTS.jsonl",
  "materialized_branch_artifacts": [
    "/home/runner/work/Loopagent/Loopagent/03_auditor_skfolio/data/upstream/main/signals_v1.parquet",
    "/home/runner/work/Loopagent/Loopagent/03_auditor_skfolio/data/upstream/main/signals_v2.parquet",
    "/home/runner/work/Loopagent/Loopagent/03_auditor_skfolio/data/upstream/main/strategy_candidate.py",
    "/home/runner/work/Loopagent/Loopagent/03_auditor_skfolio/data/upstream/main/ml_signals_v2.parquet",
    "/home/runner/work/Loopagent/Loopagent/03_auditor_skfolio/data/upstream/main/strategy_candidate.py",
    "/home/runner/work/Loopagent/Loopagent/03_auditor_skfolio/data/upstream/main/EXPERIMENTS.jsonl",
    "/home/runner/work/Loopagent/Loopagent/03_auditor_skfolio/data/upstream/session-2-qlib-rd-loop/ml_signals_v2.parquet",
    "/home/runner/work/Loopagent/Loopagent/03_auditor_skfolio/data/upstream/session-2-qlib-rd-loop/EXPERIMENTS.jsonl",
    "/home/runner/work/Loopagent/Loopagent/03_auditor_skfolio/data/upstream/session-1-autoresearch-vector/signals_v1.parquet",
    "/home/runner/work/Loopagent/Loopagent/03_auditor_skfolio/data/upstream/session-1-autoresearch-vector/signals_v2.parquet",
    "/home/runner/work/Loopagent/Loopagent/03_auditor_skfolio/data/upstream/session-1-autoresearch-vector/strategy_candidate.py",
    "/home/runner/work/Loopagent/Loopagent/03_auditor_skfolio/data/upstream/session-1-autoresearch-vector/strategy_candidate.py",
    "/home/runner/work/Loopagent/Loopagent/03_auditor_skfolio/data/upstream/session-1-autoresearch-vector/EXPERIMENTS.jsonl"
  ],
  "harness_rows": 2257,
  "harness_assets": [
    "GLD",
    "IEF",
    "QQQ",
    "SHY",
    "SPY",
    "TLT"
  ],
  "signal_source": "vector_live",
  "upstream_audit_enabled": true,
  "selected_session1_signal": "/home/runner/work/Loopagent/Loopagent/03_auditor_skfolio/data/upstream/session-1-autoresearch-vector/signals_v2.parquet",
  "overfit_track": {
    "mode": "live_vector_candidate_audit",
    "signal_source": "vector_live",
    "candidate_path": "/home/runner/work/Loopagent/Loopagent/01_autoresearch_vector/strategy_candidate.py",
    "structure": "monthly_parity",
    "val_sharpe": 1.5055561959745074,
    "holdout_sharpe": 0.6927039212561994,
    "retention_ratio": 0.46009834977154745,
    "val_turnover": 1.0192362300151876,
    "holdout_turnover": 0.856139541933822,
    "leakage_diff": 0.0,
    "market_data_provenance": "yfinance_vector_universe"
  }
}
```

## Track B — overfit gate

| Metric | Value | Threshold | Verdict |
|---|---:|---:|---|
| Deflated Sharpe Ratio | 0.0666 | >= 0.950 | FAIL |
| Probability of Backtest Overfitting | 1.0000 | <= 0.300 | FAIL |
| OOS/IS Sharpe retention | 46.01% | >= 50% | FAIL |
| Random-entry null percentile | 99.60% | diagnostic | INFO |
| Random-entry null p95 Sharpe | 0.485 | diagnostic | INFO |

### PBO split details

No CPCV split details available.

## Track C — allocator and tail-risk loop

| allocator                    | passed   |   sharpe |   annualized_volatility |   max_drawdown |     cvar_95 |   crisis_2020_sharpe |   crisis_2022_sharpe |   synthetic_factor_shock_cvar_95 |   turnover_annualized |   net_sharpe_after_cost | diagnostics                                                 |
|:-----------------------------|:---------|---------:|------------------------:|---------------:|------------:|---------------------:|---------------------:|---------------------------------:|----------------------:|------------------------:|:------------------------------------------------------------|
| inverse_volatility           | True     |  1.28623 |               0.0324927 |     -0.0683315 | -0.00472284 |             1.95358  |             -2.19488 |                     -0.00473524  |              0.898334 |                 1.28623 | crisis regime weakness: 2020 Sharpe 1.95, 2022 Sharpe -2.19 |
| distributionally_robust_cvar | True     |  1.05918 |               0.0782119 |     -0.137352  | -0.0119731  |             0.660117 |             -1.7806  |                     -0.000776741 |              0.762631 |                 1.05918 | crisis regime weakness: 2020 Sharpe 0.66, 2022 Sharpe -1.78 |
| hierarchical_risk_parity     | True     |  1.64382 |               0.0163921 |     -0.0162613 | -0.00234828 |             4.5793   |              0       |                     -0.0023814   |              0.565087 |                 1.64382 | none                                                        |
| nested_clusters_cvar         | True     |  1.93664 |               0.01302   |     -0.01322   | -0.00185046 |             2.86239  |              0       |                     -0.00178017  |              0.650402 |                 1.93664 | none                                                        |

## skfolio primitives exercised

- `CombinatorialPurgedCV` with purging and embargoing for CPCV/PBO and allocator recombined-path diagnostics
- `WalkForward` for causal IS/OOS retention measurement
- `InverseVolatility`, `HierarchicalRiskParity`, `NestedClustersOptimization`, and `DistributionallyRobustCVaR` allocation loops
- `MeanRisk` with `RiskMeasure.CVAR` as the NCO inner estimator
- `SyntheticData` vine-copula sampling plus deterministic common-factor shock stress tests

## Rejection feedback policy

Every rejection is appended to `NEXT_HYPOTHESES.md` and summarized in `STATE.md`. Future loops must address the exact root cause before adding complexity or increasing trial count.
