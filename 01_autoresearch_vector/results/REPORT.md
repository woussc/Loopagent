# Autoresearch Vector Report

## Final surviving hypothesis

`v2-trial-036` — exploit best trial v1-trial-030: mutate max_gross 0.9703416771282753→1.0, regime_window 169→220, w_avwap 0.8700593072658516→1.072990729387367

## Round governance

- Active round: `v2`. Round 1 is invalidated for methodology bugs; its rows are preserved append-only and still count in cumulative trial numbering.
- Round 2 corrections: target-percent sizing uses prior valuations rather than same-session ETF opens, flagged bad ticks are non-tradable, and non-tradable/pre-listing series are excluded before signal ranking and cross-sectional scoring.
- Locked holdout use: round 1 consumed one run and round 2 consumed exactly one superseding run after selection was frozen; no holdout rows were used for iteration.

## Metrics

| Window | Sharpe | Max drawdown | CAGR | Total return | Annual one-way turnover |
|---|---:|---:|---:|---:|---:|
| In-sample 2015-01-01..2022-12-31 | 0.886 | -12.14% | 6.50% | 65.38% | 18.70x |
| Validation 2023-01-01..2024-11-30 | 1.640 | -7.08% | 14.81% | 30.10% | 23.05x |
| Locked 2024-12-01..2026-12-01 (single final run) | -0.479 | -8.73% | -4.12% | -8.01% | 23.02x |

## Risk and execution controls

- Execution: end-of-day weights shifted by exactly one bar and filled at next open.
- Costs: 10 bps per ETF trade and 20 bps per crypto spot trade.
- Parameter-neighbor worst in-sample Sharpe drop: 5.61% across 10 adjacent variants.
- Monte Carlo bust probability at -25% drawdown threshold: 0.20%; mean simulated max drawdown -14.92%; 95th percentile -10.75%.
- Future-data audit: static forbidden-token scan plus future-mutation probe; final incumbent passed both.

## Experiment account

- Trials completed: 41; kept 12; discarded/crashed 29.
- Principal failure modes: harness empty-reason bug false rejection (corrected at trial 16) (15x); validation Sharpe 1.440 did not improve incumbent 1.640 (1x); validation Sharpe 1.508 did not improve incumbent 1.616 (1x); validation Sharpe 1.523 did not improve incumbent 1.584 (1x); validation Sharpe 1.536 did not improve incumbent 1.625 (1x).
- Harness note: the first 15 rows marked `unknown rejection` were false rejections caused by a one-line keep-gate bug. The rows were preserved append-only; the best eligible trial was re-evaluated and reinstated as trial 16 before 15 additional autonomous iterations.

## Artifacts

- `signals_v2.parquet`: final causal end-of-day target weights.
- `tearsheet_validation_v2.html` and `tearsheet_locked_holdout_v2.html`: quantstats reports.
- `final_evaluation_v2.json`: machine-readable metrics.
- `data_quality.json`: per-symbol cache and bad-tick report.

## Known limitations

Carry is a proxy from risk-adjusted total return because financing rates, yields, and crypto borrow/term-structure data are outside this session's public data universe. The mixed ETF/crypto panel uses ETF-open sessions; crypto weekend movement enters at the next session. This is a research backtest, not a live-trading mandate.
