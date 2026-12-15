# Hostile Statistical Auditor Report

Generated: `2026-12-15T16:27:17Z`

## Executive verdict

- Leakage red-team: **PASS**
- Multiple-testing gate: **FAIL**
- Approved strategies: **0**

## Artifact discovery

```json
{
  "price_provenance": "public-etf-cache",
  "artifact_discovery": {
    "signals_v1": null,
    "ml_signals_v2": null,
    "experiments": "C:\\Users\\Administrator\\repos\\Loopagent\\EXPERIMENTS.jsonl"
  },
  "signal_adapters": [],
  "n_trials_exact": 0,
  "harness_rows": 2249,
  "harness_assets": [
    "GLD",
    "IEF",
    "QQQ",
    "SHY",
    "SPY",
    "TLT"
  ]
}
```

## Track B — overfit gate

| Metric | Value | Threshold | Verdict |
|---|---:|---:|---|
| Deflated Sharpe Ratio | 0.9539 | >= 0.950 | PASS |
| Probability of Backtest Overfitting | 0.9286 | <= 0.300 | FAIL |
| OOS/IS Sharpe retention | 115.94% | >= 50% | PASS |
| Random-entry null percentile | 93.60% | diagnostic | INFO |
| Random-entry null p95 Sharpe | 1.042 | diagnostic | INFO |

### PBO split details

|   split | best_in_sample   |   in_sample_sharpe |   oos_sharpe |   oos_relative_rank |     logit | overfit_failure   |
|--------:|:-----------------|-------------------:|-------------:|--------------------:|----------:|:------------------|
|       0 | momentum_42      |           0.672388 |   0.527009   |            0.166667 | -1.60944  | True              |
|       1 | momentum_21      |           0.662614 |   0.280082   |            0.166667 | -1.60944  | True              |
|       2 | momentum_42      |           1.12614  |  -0.888266   |            0.333333 | -0.693147 | True              |
|       3 | momentum_42      |           0.951274 |  -0.261363   |            0.333333 | -0.693147 | True              |
|       4 | momentum_42      |           0.756956 |   0.22706    |            0.166667 | -1.60944  | True              |
|       5 | momentum_42      |           0.667237 |   0.55481    |            0.5      |  0        | False             |
|       6 | momentum_42      |           1.03749  |  -0.541654   |            0.166667 | -1.60944  | True              |
|       7 | momentum_126     |           0.423033 |   1.11271    |            0.166667 | -1.60944  | True              |
|       8 | momentum_189     |           0.786454 |   0.175692   |            0.333333 | -0.693147 | True              |
|       9 | momentum_126     |           0.68518  |   0.220617   |            0.166667 | -1.60944  | True              |
|      10 | momentum_126     |           0.401632 |   1.24524    |            0.166667 | -1.60944  | True              |
|      11 | momentum_126     |           0.398746 |   1.42812    |            0.166667 | -1.60944  | True              |
|      12 | momentum_189     |           0.706325 |   0.18575    |            0.166667 | -1.60944  | True              |
|      13 | momentum_21      |           0.88729  |   0.00162994 |            0.166667 | -1.60944  | True              |
|      14 | momentum_189     |           0.607718 |   0.48988    |            0.166667 | -1.60944  | True              |
|      15 | momentum_21      |           0.379709 |   1.1089     |            0.166667 | -1.60944  | True              |
|      16 | momentum_21      |           0.369448 |   1.14384    |            0.166667 | -1.60944  | True              |
|      17 | momentum_189     |           0.702937 |   0.262305   |            0.166667 | -1.60944  | True              |
|      18 | momentum_189     |           1.07268  |  -0.456182   |            0.166667 | -1.60944  | True              |
|      19 | momentum_21      |           0.821506 |   0.0520723  |            0.166667 | -1.60944  | True              |
|      20 | momentum_21      |           0.815125 |   0.120432   |            0.166667 | -1.60944  | True              |
|      21 | momentum_189     |           1.2451   |  -0.532565   |            0.166667 | -1.60944  | True              |
|      22 | momentum_63      |           0.663203 |   0.300985   |            0.166667 | -1.60944  | True              |
|      23 | momentum_63      |           0.613997 |   0.492564   |            0.166667 | -1.60944  | True              |
|      24 | momentum_189     |           0.994622 |  -0.524577   |            0.166667 | -1.60944  | True              |
|      25 | momentum_63      |           0.402696 |   1.36297    |            0.166667 | -1.60944  | True              |
|      26 | momentum_42      |           0.710352 |   0.478225   |            0.333333 | -0.693147 | True              |
|      27 | momentum_42      |           0.587891 |   0.750876   |            0.666667 |  0.693147 | False             |

## Track C — allocator and tail-risk loop

| allocator                    | passed   |   sharpe |   annualized_volatility |   max_drawdown |     cvar_95 |   crisis_2020_sharpe |   crisis_2022_sharpe |   synthetic_factor_shock_cvar_95 |   turnover_annualized |   net_sharpe_after_cost | diagnostics                                                 |
|:-----------------------------|:---------|---------:|------------------------:|---------------:|------------:|---------------------:|---------------------:|---------------------------------:|----------------------:|------------------------:|:------------------------------------------------------------|
| inverse_volatility           | True     |  1.28926 |               0.0327919 |     -0.0685737 | -0.00474444 |             2.04325  |             -2.17204 |                      -0.00484609 |              0.879801 |                 1.28926 | crisis regime weakness: 2020 Sharpe 2.04, 2022 Sharpe -2.17 |
| distributionally_robust_cvar | True     |  1.06699 |               0.079474  |     -0.137359  | -0.0121199  |             0.762771 |             -1.75079 |                       0          |              0.541258 |                 1.06699 | crisis regime weakness: 2020 Sharpe 0.76, 2022 Sharpe -1.75 |
| hierarchical_risk_parity     | True     |  1.66738 |               0.0163984 |     -0.0162345 | -0.00235105 |             4.67064  |              0       |                      -0.00239943 |              0.567529 |                 1.66738 | none                                                        |
| nested_clusters_cvar         | True     |  1.93524 |               0.0131394 |     -0.0132172 | -0.00186692 |             2.70851  |              0       |                      -0.00178805 |              0.655125 |                 1.93524 | none                                                        |

## skfolio primitives exercised

- `CombinatorialPurgedCV` with purging and embargoing for CPCV/PBO and allocator recombined-path diagnostics
- `WalkForward` for causal IS/OOS retention measurement
- `InverseVolatility`, `HierarchicalRiskParity`, `NestedClustersOptimization`, and `DistributionallyRobustCVaR` allocation loops
- `MeanRisk` with `RiskMeasure.CVAR` as the NCO inner estimator
- `SyntheticData` vine-copula sampling plus deterministic common-factor shock stress tests

## Rejection feedback policy

Every rejection is appended to `NEXT_HYPOTHESES.md` and summarized in `STATE.md`. Future loops must address the exact root cause before adding complexity or increasing trial count.
