# Loopagent State

Updated: 2026-12-16 UTC

## Repository state

- Integration branch under review: `session-2-qlib-rd-loop`, now including the Session 4 orchestrator/execution work merged from `main`.
- `02_qlib_rd_loop` contains the completed Qlib factor-mining pipeline and a frozen downstream production contract at `02_qlib_rd_loop/results/production_model_spec.json`.
- `03_auditor_skfolio/results/approved_strategies.json` is vendored from the inspected Session 3 artifact; its `approved_strategies` array is empty, so execution currently uses the verified fallback volatility-targeted momentum strategy.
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

Hard autonomous success gate: `DSR >= 0.95`, `PBO <= 0.30`, and a positive finite 2-tick delayed-fill stress Sharpe with nonzero fills.

- Sharpe target: met by the loose research helper
- PBO target: met
- Strict DSR success gate: not yet met
- The autonomous runner re-reads this state before every mutation and stops before spawning work once the hard gate or the 500-trial cap is reached.

## Operational status

- Canonical orchestration: `orchestrator/autonomous_runner.py`, running in GitHub Actions on `ubuntu-latest` or locally with `LLM_PROVIDER` set to `gemini`, `openai`, `anthropic`, `openrouter`, `ollama`, or zero-cost `rule_based`.
- Devin dependency: removed from the canonical loop. `orchestrator/legacy_devin.py` is retained only as optional legacy reference.
- Optional auto-merge: guarded by repository variable `ENABLE_AUTO_MERGE=true`, restricted to same-repository automation-authored PRs, and blocked unless `verify-loop` passes and literal `PAPER_ONLY = True` is verified.
- Mutation boundary: only numeric constants inside `EVOLVE-BLOCK` in `01_autoresearch_vector/strategy_candidate.py` are accepted; arbitrary LLM-generated executable code is rejected.
- Qlib headless evolution: `python 02_qlib_rd_loop/rd_loop.py --rounds N --llm-provider none --output-signals ...` with deterministic zero-cost factor mutations.
- Risk audit JSONL files: persisted under `04_nautilus_exec/artifacts/risk_audits/`.

## Safety constraints for the next session

1. Keep `PAPER_ONLY=True` and do not implement live routing.
2. Preserve the one-bar shift in vectorized research and `tests/test_no_leakage.py`.
3. Do not use Freqtrade's backtester; use it only as an operations reference.
4. Inspect installed NautilusTrader v2 stubs before changing execution APIs.
5. Append experiments; do not rewrite historical `EXPERIMENTS.jsonl` rows except during an explicitly documented regeneration.
6. Do not rerun the frozen corrected Qlib locked holdout without explicit user authorization.
