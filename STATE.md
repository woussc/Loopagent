# Loopagent State

Updated: 2026-12-16 UTC

## Repository state

- Integration branch under review: `session-2-qlib-rd-loop`, now including the Session 4 orchestrator/execution work merged from `main`.
- `02_qlib_rd_loop` contains the completed Qlib factor-mining pipeline and a frozen downstream production contract at `02_qlib_rd_loop/results/production_model_spec.json`.
- `03_auditor_skfolio/results/approved_strategies.json` currently has an empty `approved_strategies` array because the hostile auditor correctly rejects the upstream signal evidence; execution therefore uses the verified fallback volatility-targeted momentum strategy.
- `signals_v1.parquet` and superseding `signals_v2.parquet` are present on `origin/session-1-autoresearch-vector`; `ml_signals_v2.parquet` is present in `02_qlib_rd_loop/results/` on this branch.
- Exact execution engine pin: `nautilus_trader==2.0.0rc11` on Python 3.13+.
- Exact Qlib research stack: `pyqlib>=0.9.7` on Python 3.11/3.12; `pyqlib` currently has no cp313 wheels, so the two research/execution environments are intentionally split.
- Execution remains paper-only. Live routing is intentionally unimplemented.
- `EXPERIMENTS.jsonl` is the combined append-only audit ledger for Qlib research events and execution stress trials; invalidated rows are retained and corrections are appended.

## Active quality gates

- Future-mutation leakage red-team: required pass.
- Deflated Sharpe Ratio: `DSR >= 0.95` (independent auditor / autonomous execution gate).
- Probability of Backtest Overfitting: `PBO <= 0.30`.
- Out-of-sample retention: `OOS Sharpe >= 50% of IS Sharpe` for independent auditor evaluation.
- Qlib two-session forward labels require purging/embargoing rows that cross every walk-forward or locked-holdout boundary.
- No forward filling or negative-lag factor references are permitted.

## Qlib temporal governance and frozen model

- Train: 2015-01-01 through 2021-12-31.
- Validation: 2022-01-01 through 2024-11-30, with the final two label-horizon sessions purged when evaluating or fitting against locked holdout.
- Locked holdout: 2024-12-01 through 2026-12-01; the original flawed run is invalidated and one user-authorized corrected superseding evaluation is frozen.
- Corrected holdout net annualized return: `0.12584986220470418`.
- Corrected holdout net Sharpe: `0.6210519375191417`.
- Corrected holdout RankIC: `0.009783946546129229`.
- Corrected validation ensemble RankIC: `0.0161981930072408`; validation is feature-selection evidence, not untouched true OOS evidence.
- Completed corrected factor rounds: 5/5; trials: 50/50; kept evolved factors: 0; production features: 39 pruned Alpha158 inputs.
- Post-holdout validation-only remediation completed two iterations because the predeclared RankIC degradation trigger fired; those iterations did not alter the frozen holdout.

## Current execution verifier metrics

Source: `04_nautilus_exec/execution_stress_report.json` generated from deterministic seed `734`, 120 rows.

- Vectorized reference Sharpe: `2.183450065862034`
- Best event-driven Sharpe: `2.2049234546241356`
- PBO proxy: `0.0`
- DSR proxy: `0.9328877062439163` for the best `2_tick_delayed_2x_fee` candidate across the 9 trials in the current verifier batch
- Best dead-band by case: `0.06` for all three friction cases
- Best Sharpe by case:
  - `0_tick_baseline`: `2.2049234546241356`
  - `1_tick_beyond_spread`: `2.182630300471024`
  - `2_tick_delayed_2x_fee`: `2.1392619288187005`
- Minimum observed Sharpe decay across all iterations: `-0.021473388762101475`
- Maximum observed Sharpe decay across all iterations: `0.10456125645687031`

## Autonomous execution target gate

Hard autonomous success gate: `DSR >= 0.95`, `PBO <= 0.30`, a positive finite 2-tick delayed-fill stress Sharpe with nonzero fills, and locked-holdout retention of at least 50% for upstream signal audits.

- Sharpe target: met by the loose research helper
- PBO target: met
- Strict DSR success gate: not met by either the execution proxy or the hostile upstream audit.
- Locked-holdout retention gate: not met by the hostile upstream audit.
- The autonomous runner re-reads this state before every mutation and stops before spawning work once the hard gate or the 500-trial cap is reached.

## Operational status

- Canonical orchestration: `orchestrator/autonomous_runner.py`, running in GitHub Actions on `ubuntu-latest` or locally with `LLM_PROVIDER` set to `gemini`, `openai`, `anthropic`, `openrouter`, `ollama`, or zero-cost `rule_based`.
- Devin dependency: removed from the canonical loop. `orchestrator/legacy_devin.py` is retained only as optional legacy reference.
- Optional auto-merge: guarded by repository variable `ENABLE_AUTO_MERGE=true`, restricted to same-repository automation-authored PRs, and blocked unless `verify-loop` passes and literal `PAPER_ONLY = True` is verified.
- Mutation boundary: only numeric constants inside `EVOLVE-BLOCK` in `01_autoresearch_vector/strategy_candidate.py` are accepted; arbitrary LLM-generated executable code is rejected.
- Qlib headless evolution: `python 02_qlib_rd_loop/rd_loop.py --rounds N --llm-provider none --output-signals ...` with deterministic zero-cost factor mutations.
- Risk audit JSONL files: persisted under `04_nautilus_exec/artifacts/risk_audits/`.



## Latest auditor diagnosis

- Last run: `2026-12-16T01:19:41Z`
- Track A leakage red-team: `PASS`
- Track B overfit gate: `FAIL`; DSR `0.914`, PBO `0.286`, retention `-37.1%`, N_trials `41`
- Track C allocator loop: globally approved `none`; clean allocator diagnostics `hierarchical_risk_parity, nested_clusters_cvar`; flagged `inverse_volatility, distributionally_robust_cvar`
- Data provenance: `asset-yfinance`

### Root-cause feedback for future loops

- Overfit gate rejection: DSR 0.914 below 0.950 after exact cumulative N_trials=41
- Overfit gate rejection: locked-holdout Sharpe retention -37.1% below 50% (selection-window Sharpe 1.11, locked holdout -0.41)
- `inverse_volatility`: crisis regime weakness: 2020 Sharpe 1.95, 2022 Sharpe -2.19
- `distributionally_robust_cvar`: crisis regime weakness: 2020 Sharpe 0.66, 2022 Sharpe -1.78
- `hierarchical_risk_parity`: passed allocator stress/tail diagnostics
- `nested_clusters_cvar`: passed allocator stress/tail diagnostics

## Operational instructions for future loops

- Do not increase signal complexity when any overfit gate fails; first reduce effective trial count and freeze validation splits.
- Treat future-mutation leakage tests as a hard stop: no optimization or allocator experiment counts as evidence while they fail.
- Reuse this auditor's exact CPCV purging/embargo settings before changing Session 1 or Session 2 hypotheses.

## Safety constraints for the next session

1. Keep `PAPER_ONLY=True` and do not implement live routing.
2. Preserve the one-bar shift in vectorized research and `tests/test_no_leakage.py`.
3. Do not use Freqtrade's backtester; use it only as an operations reference.
4. Inspect installed NautilusTrader v2 stubs before changing execution APIs.
5. Append experiments; do not rewrite historical `EXPERIMENTS.jsonl` rows except during an explicitly documented regeneration.
6. Do not rerun the frozen corrected Qlib locked holdout without explicit user authorization.
7. Do not increase signal complexity when any overfit gate fails; first reduce effective trial count and freeze validation splits.
8. Treat future-mutation leakage tests as a hard stop: no optimization or allocator experiment counts as evidence while they fail.
9. Reuse the auditor's exact CPCV purging/embargo settings before changing Session 1 or Session 2 hypotheses.
