# Autoresearch Vector Report

## Final surviving hypothesis

`v1-trial-030` — exploit best trial v1-trial-028 with Gaussian neighborhood mutation

## Metrics

| Window | Sharpe | Max drawdown | CAGR | Total return | Annual one-way turnover |
|---|---:|---:|---:|---:|---:|
| In-sample 2015-01-01..2022-12-31 | 1.072 | -11.43% | 7.97% | 84.57% | 18.34x |
| Validation 2023-01-01..2024-11-30 | 1.644 | -5.86% | 14.44% | 29.30% | 22.19x |
| Locked 2024-12-01..2026-12-01 (single final run) | -0.292 | -7.91% | -2.66% | -5.20% | 21.33x |

## Risk and execution controls

- Execution: end-of-day weights shifted by exactly one bar and filled at next open.
- Costs: 10 bps per ETF trade and 20 bps per crypto spot trade.
- Parameter-neighbor worst in-sample Sharpe drop: 4.51% across 10 adjacent variants.
- Monte Carlo bust probability at -25% drawdown threshold: 0.00%; mean simulated max drawdown -13.61%; 95th percentile -9.57%.
- Future-data audit: static forbidden-token scan plus future-mutation probe; final incumbent passed both.

## Experiment account

- Trials completed: 31; kept 10; discarded/crashed 21.
- Principal failure modes: harness empty-reason bug false rejection (corrected at trial 16) (15x); validation Sharpe 1.523 did not improve incumbent 1.584 (1x); validation Sharpe 1.536 did not improve incumbent 1.625 (1x); validation Sharpe 1.558 did not improve incumbent 1.565 (1x); validation Sharpe 1.558 did not improve incumbent 1.630 (1x).
- Harness note: the first 15 rows marked `unknown rejection` were false rejections caused by a one-line keep-gate bug. The rows were preserved append-only; the best eligible trial was re-evaluated and reinstated as trial 16 before 15 additional autonomous iterations.

## Artifacts

- `signals_v1.parquet`: final causal end-of-day target weights.
- `tearsheet_validation.html` and `tearsheet_locked_holdout.html`: quantstats reports.
- `final_evaluation.json`: machine-readable metrics.
- `data_quality.json`: per-symbol cache and bad-tick report.

## Known limitations

Carry is a proxy from risk-adjusted total return because financing rates, yields, and crypto borrow/term-structure data are outside this session's public data universe. The mixed ETF/crypto panel uses ETF-open sessions; crypto weekend movement enters at the next session. This is a research backtest, not a live-trading mandate.
