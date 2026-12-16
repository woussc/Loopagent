# Loopagent state

Updated: 2026-12-16 UTC

## Repository state

- `main` now includes the Session 4 Nautilus execution verifier and autonomous orchestrator; this branch integrates that work with the full Session 3 hostile skfolio auditor.
- Execution remains paper-only. Live routing is intentionally unimplemented.
- Exact execution engine pin: `nautilus_trader==2.0.0rc11`.
- `03_auditor_skfolio/results/approved_strategies.json` currently has an empty `approved_strategies` array because the hostile auditor correctly rejects the upstream signal evidence; execution therefore uses the verified fallback volatility-targeted momentum strategy.
- `signals_v1.parquet` and superseding `signals_v2.parquet` are present on `origin/session-1-autoresearch-vector`; `ml_signals_v2.parquet` is present on `origin/session-2-qlib-rd-loop`; the auditor materializes trusted branch artifacts until they are merged.

## Current verifier metrics

Source: `04_nautilus_exec/execution_stress_report.json` generated from deterministic seed `734`, 120 rows.

- Vectorized reference Sharpe: `2.183450065862034`
- Best event-driven Sharpe: `2.2049234546241356`
- PBO proxy: `0.0`
- DSR proxy: `0.9328877062439163` for the best `2_tick_delayed_2x_fee` candidate across the 9 trials in the current verifier batch
- Best dead-band by case: `0.06` for all three friction cases
- Best Sharpe by case: baseline `2.2049234546241356`, 1-tick `2.182630300471024`, 2-tick delayed/2x-fee `2.1392619288187005`

## Target gate

Hard autonomous success gate: `DSR >= 0.95`, `PBO <= 0.30`, positive finite 2-tick delayed-fill stress Sharpe with nonzero fills, and locked-holdout retention of at least 50% for upstream signal audits.

- Sharpe target: met by the loose research helper.
- PBO target: met by the execution proxy and current hostile auditor CPCV gate.
- Strict DSR success gate: not met by either the execution proxy or the hostile upstream audit.
- Locked-holdout retention gate: not met by the hostile upstream audit.
- The autonomous runner re-reads this state before every mutation and stops before spawning work once the hard gate or the 500-trial cap is reached.

## Operational status

- Root orchestration/tests are inherited from Session 4; the hostile auditor has 39 passing module tests on this branch.
- Canonical orchestration: `orchestrator/autonomous_runner.py`, running in GitHub Actions on `ubuntu-latest` or locally with `LLM_PROVIDER` set to `gemini`, `openai`, `anthropic`, `openrouter`, `ollama`, or zero-cost `rule_based`.
- Devin dependency: removed from the canonical loop. `orchestrator/legacy_devin.py` is retained only as optional legacy reference.
- Mutation boundary: only numeric constants inside `EVOLVE-BLOCK` in `01_autoresearch_vector/strategy_candidate.py` are accepted; arbitrary LLM-generated executable code is rejected.
- `EXPERIMENTS.jsonl` is append-only. The merge union preserves Session 3 auditor rows and Session 4 execution-stress rows.

## Safety constraints for the next session

1. Keep `PAPER_ONLY=True` and do not implement live routing.
2. Preserve the one-bar shift in vectorized research and all future-mutation leakage tests.
3. Do not use Freqtrade's backtester; use it only as an operations reference.
4. Inspect installed NautilusTrader v2 stubs before changing execution APIs.
5. Append experiments; do not rewrite historical `EXPERIMENTS.jsonl` rows except during an explicitly documented regeneration.
6. Do not increase signal complexity when any overfit gate fails; first reduce effective trial count and freeze validation splits.
7. Treat future-mutation leakage tests as a hard stop: no optimization or allocator experiment counts as evidence while they fail.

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
