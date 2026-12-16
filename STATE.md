# Loopagent state

Updated: 2026-12-16 UTC

## Repository state

- Branch under review: `session-4-nautilus-orchestrator`.
- Bootstrap caveat: the repository was empty when this branch started. `01_data`, `02_research`, and `03_auditor_skfolio` are minimal verified scaffolds created so module 04 has deterministic inputs.
- `03_auditor_skfolio/results/approved_strategies.json` is vendored from the inspected `origin/session-3-auditor-skfolio` artifact; its `approved_strategies` array is empty, so execution uses the verified fallback volatility-targeted momentum strategy.
- Exact execution engine pin: `nautilus_trader==2.0.0rc11` (latest published v2 RC at implementation time; no stable v2 was published).
- Execution remains paper-only. Live routing is intentionally unimplemented.

## Current verifier metrics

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

## Target gate

Hard autonomous success gate: `DSR >= 0.95`, `PBO <= 0.30`, and a positive finite 2-tick delayed-fill stress Sharpe with nonzero fills.

- Sharpe target: met by the loose research helper
- PBO target: met
- Strict DSR success gate: not yet met
- The autonomous runner re-reads this state before every mutation and stops before spawning work once the hard gate or the 500-trial cap is reached.

## Operational status

- `pytest`: 39 tests passed locally after the Devin-free orchestrator refactor; `EXPERIMENTS.jsonl` verification is OK with 19 rows.
- Runner smoke verification: `rule_based` dry-run succeeded; execute-mode losers commit ledger-valid evidence, two consecutive loser cycles accumulated trials through `auto-loop/evidence`, a forced winner produced separate evidence/candidate commits, and a concurrent evidence-publish race consolidated both ledgers in disposable git copies.
- `EXPERIMENTS.jsonl`: 18 execution iterations recorded across two append-only stress-matrix runs.
- Risk audit JSONL files: persisted under `04_nautilus_exec/artifacts/risk_audits/`.
- Canonical orchestration: `orchestrator/autonomous_runner.py`, running in GitHub Actions on `ubuntu-latest` or locally with `LLM_PROVIDER` set to `gemini`, `openai`, `anthropic`, `openrouter`, `ollama`, or zero-cost `rule_based`.
- Devin dependency: removed from the canonical loop. `orchestrator/legacy_devin.py` is retained only as optional legacy reference.
- Optional auto-merge: guarded by repository variable `ENABLE_AUTO_MERGE=true`, restricted to same-repository automation-authored PRs, and blocked unless `verify-loop` passes and literal `PAPER_ONLY = True` is verified.
- Mutation boundary: only numeric constants inside `EVOLVE-BLOCK` in `01_autoresearch_vector/strategy_candidate.py` are accepted; arbitrary LLM-generated executable code is rejected.

## Safety constraints for the next session

1. Keep `PAPER_ONLY=True` and do not implement live routing.
2. Preserve the one-bar shift in vectorized research and `tests/test_no_leakage.py`.
3. Do not use Freqtrade's backtester; use it only as an operations reference.
4. Inspect installed NautilusTrader v2 stubs before changing execution APIs.
5. Append experiments; do not rewrite historical `EXPERIMENTS.jsonl` rows except during an explicitly documented regeneration.
