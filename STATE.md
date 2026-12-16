# Loopagent State

Updated: 2026-12-16 UTC

## Vector research state

- Best experiment: `v2-trial-036` — exploit best trial v1-trial-030: mutate max_gross 0.9703416771282753→1.0, regime_window 169→220, w_avwap 0.8700593072658516→1.072990729387367
- IS Sharpe: 0.886
- Validation Sharpe: 1.640
- Validation MaxDD: -7.08%
- Validation annual one-way turnover: 23.05x
- Trials completed in vector loop: 41
- Last vector commit hash before the main-integration merge: `eebfabd`
- Active vector branch: `session-1-autoresearch-vector`
- Round 2 evidence is frozen in `01_autoresearch_vector/results/`; no round-v3 locked-holdout evidence exists.
- `signals_v1.parquet`, superseding `signals_v2.parquet`, and Qlib `ml_signals_v2.parquet` are all present on this integrated branch.

### Vector active bottlenecks

- Validation sample is short; parameter-neighbor instability and turnover are the main rejection causes.
- `v2-trial-036` was regime-overfit: validation Sharpe 1.640 versus IS Sharpe 0.886 preceded locked Sharpe -0.479.
- The Round 2 winner's exponential smoothing diluted intended `top_n=6` breadth into about 19.94 nonzero positions out of 20; future rounds use sparse low-degree structural templates instead.
- Carry is only a total-return/volatility proxy because no financing, yield, or term-structure feed is in scope.

### Vector next 5 untested hypotheses

1. Explore structural template: cross-asset trend with IEF/cash canary filter.
2. Explore structural template: low-turnover monthly inverse-volatility parity.
3. Explore structural template: vol-targeted defensive parity.
4. Exploit the best surviving structural template only after all three families have artifact evidence.
5. Add breadth-consistency and drift-aware turnover audits before any return to daily-rebalanced candidates.

### Vector checkpoint and holdout control

Finalized round v2 after one superseding locked-holdout run; see `01_autoresearch_vector/results/REPORT.md`. Standalone headless infrastructure routes round-v3 iteration through `python -m 01_autoresearch_vector.run_loop --iterations 10 --llm-provider none`; normal iteration never consumes the locked holdout.

`2024-12-01` through `2026-12-01` is forbidden during iteration. No trial may train, select, validate, CPCV-score, or compare trials on it; each research round may consume it once only after selection is frozen.

## Qlib factor-model state

- Qlib dataset: 30 liquid US ETFs + 30 large-cap liquid equities, adjusted daily OHLCV, 2015-01-02 through 2026-12-01.
- Production contract: `02_qlib_rd_loop/results/production_model_spec.json` with 39 pruned Alpha158 features, rolling-model configuration, temporal purge metadata, artifact paths, and signal SHA-256.
- Train: 2015-01-01 through 2021-12-31; validation: 2022-01-01 through 2024-11-30 with the final two label-horizon sessions purged; locked holdout: 2024-12-01 through 2026-12-01.
- The original flawed Qlib holdout is retained as `invalidated_leakage_bug`; one user-authorized corrected superseding evaluation is frozen and must not be rerun without explicit user authorization.
- Corrected Qlib holdout net annualized return: `0.12584986220470418`; net Sharpe: `0.6210519375191417`; RankIC: `0.009783946546129229`.
- Corrected validation ensemble RankIC: `0.0161981930072408`; validation is feature-selection evidence, not untouched true OOS evidence.
- Corrected factor rounds completed: 5/5; trials: 50/50; kept evolved factors: 0.
- Post-holdout validation-only remediation completed two iterations because the predeclared RankIC degradation trigger fired; those iterations did not alter the frozen holdout.
- Headless future rounds use `python 02_qlib_rd_loop/rd_loop.py --rounds N --llm-provider none --output-signals ...`; `none` is deterministic zero-cost mutation mode.
- Qlib requires Python 3.11/3.12 because `pyqlib` has no cp313 wheels; vector research, hostile audit, and Nautilus execution use Python 3.13+.

## Hostile auditor state

- `main` now includes the Session 4 Nautilus execution verifier and autonomous orchestrator; this branch integrates that work with the full Session 3 hostile skfolio auditor.
- `03_auditor_skfolio/results/approved_strategies.json` currently has an empty `approved_strategies` array because the hostile auditor correctly rejects the upstream signal evidence; execution therefore uses the verified fallback volatility-targeted momentum strategy.
- Last auditor run: `2026-12-16T01:19:41Z`
- Track A leakage red-team: `PASS`
- Track B overfit gate: `FAIL`; DSR `0.914`, PBO `0.286`, retention `-37.1%`, N_trials `41`
- Track C allocator loop: globally approved `none`; clean allocator diagnostics `hierarchical_risk_parity, nested_clusters_cvar`; flagged `inverse_volatility, distributionally_robust_cvar`
- Data provenance: `asset-yfinance`

### Auditor root-cause feedback

- Overfit gate rejection: DSR 0.914 below 0.950 after exact cumulative N_trials=41.
- Overfit gate rejection: locked-holdout Sharpe retention -37.1% below 50% (selection-window Sharpe 1.11, locked holdout -0.41).
- `inverse_volatility`: crisis regime weakness: 2020 Sharpe 1.95, 2022 Sharpe -2.19.
- `distributionally_robust_cvar`: crisis regime weakness: 2020 Sharpe 0.66, 2022 Sharpe -1.78.
- `hierarchical_risk_parity`: passed allocator stress/tail diagnostics.
- `nested_clusters_cvar`: passed allocator stress/tail diagnostics.

## Nautilus execution state

Source: `04_nautilus_exec/execution_stress_report.json` generated from deterministic seed `734`, 120 rows.

- Vectorized reference Sharpe: `2.183450065862034`
- Best event-driven Sharpe: `2.2049234546241356`
- PBO proxy: `0.0`
- DSR proxy: `0.9328877062439163` for the best `2_tick_delayed_2x_fee` candidate across the 9 trials in the verifier batch
- Best dead-band by case: `0.06` for all three friction cases
- Best Sharpe by case: baseline `2.2049234546241356`, 1-tick `2.182630300471024`, 2-tick delayed/2x-fee `2.1392619288187005`
- Minimum observed Sharpe decay: `-0.021473388762101475`
- Maximum observed Sharpe decay: `0.10456125645687031`
- Exact execution engine pin: `nautilus_trader==2.0.0rc11`
- Execution remains paper-only. Live routing is intentionally unimplemented.

### Target gate

Hard autonomous success gate: `DSR >= 0.95`, `PBO <= 0.30`, positive finite 2-tick delayed-fill stress Sharpe with nonzero fills, and locked-holdout retention of at least 50% for upstream signal audits.

- Sharpe target: met by the loose research helper.
- PBO target: met by the execution proxy and current hostile auditor CPCV gate.
- Strict DSR success gate: not met by either the execution proxy or the hostile upstream audit.
- Locked-holdout retention gate: not met by the hostile upstream audit.
- The autonomous runner re-reads this state before every mutation and stops before spawning work once the hard gate or the 500-trial cap is reached.

### Operational status

- `EXPERIMENTS.jsonl` is append-only and now contains vector-research rows, Qlib RD rows, Session 3 auditor rows, and 18 Nautilus execution iterations across two append-only stress-matrix runs.
- Risk audit JSONL files persist under `04_nautilus_exec/artifacts/risk_audits/`.
- Root orchestration/tests are inherited from Session 4; the hostile auditor has 39 passing module tests on its branch.
- Canonical orchestration: `orchestrator/autonomous_runner.py`, running in GitHub Actions on `ubuntu-latest` or locally with `LLM_PROVIDER` set to `gemini`, `openai`, `anthropic`, `openrouter`, `ollama`, or zero-cost `rule_based`.
- Devin dependency: removed from the canonical loop. `orchestrator/legacy_devin.py` is retained only as optional legacy reference.
- Optional auto-merge: guarded by repository variable `ENABLE_AUTO_MERGE=true`, restricted to same-repository automation-authored PRs, and blocked unless `verify-loop` passes and literal `PAPER_ONLY = True` is verified.
- Mutation boundary for the Nautilus runner: only numeric constants inside `EVOLVE-BLOCK` in `04_nautilus_exec/strategy_candidate.py` are accepted; arbitrary LLM-generated executable code is rejected. This file is separate from the frozen vector-research candidate so Round 2 evidence remains hash-identical.

## Safety constraints

1. Keep `PAPER_ONLY=True` and do not implement live routing.
2. Preserve the one-bar shift in vectorized research and all future-mutation leakage tests.
3. Do not use Freqtrade's backtester; use it only as an operations reference.
4. Inspect installed NautilusTrader v2 stubs before changing execution APIs.
5. Append experiments; do not rewrite historical `EXPERIMENTS.jsonl` rows except during an explicitly documented regeneration.
6. Do not weaken vector-research or Qlib holdout governance, reuse round-v2 locked evidence for iteration, or rerun the frozen corrected Qlib locked holdout without explicit user authorization.
7. Do not increase signal complexity when any overfit gate fails; first reduce effective trial count and freeze validation splits.
8. Treat future-mutation leakage tests as a hard stop: no optimization or allocator experiment counts as evidence while they fail.
9. Reuse the auditor's exact CPCV purging/embargo settings before changing Session 1 or Session 2 hypotheses.
