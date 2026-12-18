# Hostile Statistical Auditor Report

Generated: `2026-12-18T12:59:03Z`

## Executive verdict

- Leakage red-team: **PASS**
- Multiple-testing gate: **ERROR**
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
  "n_trials_exact": 71,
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
  "harness_rows": 2252,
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
  "overfit_track": {}
}
```

## Track B — overfit gate

No valid strategy backtest metrics: track B failed before evaluation, so placeholder scores are suppressed.

### PBO split details

No CPCV split details available.

## Track C — allocator and tail-risk loop

| allocator                    | passed   |   sharpe |   annualized_volatility |   max_drawdown |     cvar_95 |   crisis_2020_sharpe |   crisis_2022_sharpe |   synthetic_factor_shock_cvar_95 |   turnover_annualized |   net_sharpe_after_cost | diagnostics                                                 |
|:-----------------------------|:---------|---------:|------------------------:|---------------:|------------:|---------------------:|---------------------:|---------------------------------:|----------------------:|------------------------:|:------------------------------------------------------------|
| inverse_volatility           | True     |  1.28184 |               0.0325218 |     -0.0683314 | -0.0047391  |             1.95366  |             -2.1949  |                      -0.00481353 |              0.900584 |                 1.28184 | crisis regime weakness: 2020 Sharpe 1.95, 2022 Sharpe -2.19 |
| hierarchical_risk_parity     | True     |  1.64408 |               0.0164072 |     -0.0162613 | -0.00235669 |             4.57977  |              0       |                      -0.00240219 |              0.566497 |                 1.64408 | none                                                        |
| distributionally_robust_cvar | True     |  1.06051 |               0.0783093 |     -0.137352  | -0.012013   |             0.660123 |             -1.78059 |                      -0.00572722 |              0.764539 |                 1.06051 | crisis regime weakness: 2020 Sharpe 0.66, 2022 Sharpe -1.78 |
| nested_clusters_cvar         | True     |  1.93479 |               0.0130313 |     -0.0132234 | -0.00185794 |             2.86299  |              0       |                      -0.00179174 |              0.652013 |                 1.93479 | none                                                        |

## skfolio primitives exercised

- `CombinatorialPurgedCV` with purging and embargoing for CPCV/PBO and allocator recombined-path diagnostics
- `WalkForward` for causal IS/OOS retention measurement
- `InverseVolatility`, `HierarchicalRiskParity`, `NestedClustersOptimization`, and `DistributionallyRobustCVaR` allocation loops
- `MeanRisk` with `RiskMeasure.CVAR` as the NCO inner estimator
- `SyntheticData` vine-copula sampling plus deterministic common-factor shock stress tests

## Rejection feedback policy

Every rejection is appended to `NEXT_HYPOTHESES.md` and summarized in `STATE.md`. Future loops must address the exact root cause before adding complexity or increasing trial count.
