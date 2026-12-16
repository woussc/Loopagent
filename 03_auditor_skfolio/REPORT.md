# Hostile Statistical Auditor Report

Generated: `2026-12-16T16:46:07Z`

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
  "n_trials_exact": 46,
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
  "harness_rows": 2250,
  "harness_assets": [
    "GLD",
    "IEF",
    "QQQ",
    "SHY",
    "SPY",
    "TLT"
  ],
  "signal_source": "qlib",
  "upstream_audit_enabled": true,
  "selected_session1_signal": "/home/runner/work/Loopagent/Loopagent/03_auditor_skfolio/data/upstream/session-1-autoresearch-vector/signals_v2.parquet",
  "overfit_track": {
    "mode": "upstream_qlib_audit",
    "signal_source": "qlib",
    "validation_report": "/home/runner/work/Loopagent/Loopagent/02_qlib_rd_loop/results/validation_qlib_backtest_report.csv",
    "holdout_report": "/home/runner/work/Loopagent/Loopagent/02_qlib_rd_loop/results/holdout_qlib_backtest_report.csv",
    "validation_rows": 730,
    "holdout_rows": 501,
    "val_sharpe": 0.47960183317851235,
    "holdout_sharpe": 0.6210519375191417,
    "retention_ratio": 1.294932367966951,
    "combined_dsr": 0.14264285913660352,
    "pbo_method": "single_curve_retention_proxy",
    "market_data_provenance": "qlib_backtest_reports"
  }
}
```

## Track B — overfit gate

| Metric | Value | Threshold | Verdict |
|---|---:|---:|---|
| Deflated Sharpe Ratio | 0.0800 | >= 0.950 | FAIL |
| Probability of Backtest Overfitting | 0.0000 | <= 0.300 | PASS |
| OOS/IS Sharpe retention | 129.49% | >= 50% | PASS |
| Random-entry null percentile | 45.60% | diagnostic | INFO |
| Random-entry null p95 Sharpe | 1.129 | diagnostic | INFO |

### PBO split details

No CPCV split details available.

## Track C — allocator and tail-risk loop

| allocator                    | passed   |   sharpe |   annualized_volatility |   max_drawdown |     cvar_95 |   crisis_2020_sharpe |   crisis_2022_sharpe |   synthetic_factor_shock_cvar_95 |   turnover_annualized |   net_sharpe_after_cost | diagnostics                                                 |
|:-----------------------------|:---------|---------:|------------------------:|---------------:|------------:|---------------------:|---------------------:|---------------------------------:|----------------------:|------------------------:|:------------------------------------------------------------|
| inverse_volatility           | True     |  1.28199 |               0.0325373 |     -0.0683313 | -0.00473911 |             1.95357  |             -2.19485 |                      -0.00484899 |              0.901468 |                 1.28199 | crisis regime weakness: 2020 Sharpe 1.95, 2022 Sharpe -2.19 |
| hierarchical_risk_parity     | True     |  1.66607 |               0.0163965 |     -0.0162612 | -0.00235129 |             4.57948  |              0       |                      -0.00240163 |              0.567071 |                 1.66607 | none                                                        |
| distributionally_robust_cvar | True     |  1.06105 |               0.0783483 |     -0.137352  | -0.012013   |             0.660114 |             -1.7806  |                       0          |              0.765304 |                 1.06105 | crisis regime weakness: 2020 Sharpe 0.66, 2022 Sharpe -1.78 |
| nested_clusters_cvar         | True     |  1.95367 |               0.0130231 |     -0.0132215 | -0.00185248 |             2.86273  |              0       |                      -0.00178668 |              0.6527   |                 1.95367 | none                                                        |

## skfolio primitives exercised

- `CombinatorialPurgedCV` with purging and embargoing for CPCV/PBO and allocator recombined-path diagnostics
- `WalkForward` for causal IS/OOS retention measurement
- `InverseVolatility`, `HierarchicalRiskParity`, `NestedClustersOptimization`, and `DistributionallyRobustCVaR` allocation loops
- `MeanRisk` with `RiskMeasure.CVAR` as the NCO inner estimator
- `SyntheticData` vine-copula sampling plus deterministic common-factor shock stress tests

## Rejection feedback policy

Every rejection is appended to `NEXT_HYPOTHESES.md` and summarized in `STATE.md`. Future loops must address the exact root cause before adding complexity or increasing trial count.
