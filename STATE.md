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

`2024-12-01` through `2026-12-01` is forbidden during iteration. No trial may train, select, or validate on it; each research round may consume it once only after selection is frozen.

## Nautilus execution state

- `03_auditor_skfolio/results/approved_strategies.json` is vendored from the inspected upstream artifact; its `approved_strategies` array is empty, so execution uses the verified fallback volatility-targeted momentum strategy.
- Exact execution engine pin: `nautilus_trader==2.0.0rc11`.
- Execution remains paper-only. Live routing is intentionally unimplemented.
- Source metrics: `04_nautilus_exec/execution_stress_report.json` generated from deterministic seed `734`, 120 rows.

### Current verifier metrics

- Vectorized reference Sharpe: `2.183450065862034`
- Best event-driven Sharpe: `2.2049234546241356`
- PBO proxy: `0.0`
- DSR proxy: `0.9328877062439163` for the best `2_tick_delayed_2x_fee` candidate across the 9 trials in the verifier batch
- Best dead-band by case: `0.06` for all three friction cases
- Best Sharpe by case: `0_tick_baseline` `2.2049234546241356`; `1_tick_beyond_spread` `2.182630300471024`; `2_tick_delayed_2x_fee` `2.1392619288187005`
- Minimum observed Sharpe decay: `-0.021473388762101475`
- Maximum observed Sharpe decay: `0.10456125645687031`

### Target gate

Hard autonomous success gate: `DSR >= 0.95`, `PBO <= 0.30`, and a positive finite 2-tick delayed-fill stress Sharpe with nonzero fills.

- Sharpe target: met by the loose research helper
- PBO target: met
- Strict DSR success gate: not yet met
- The autonomous runner re-reads this state before every mutation and stops before spawning work once the hard gate or the 500-trial cap is reached.

### Operational status

- `EXPERIMENTS.jsonl` now contains both the vector-research ledger and 18 Nautilus execution iterations across two append-only stress-matrix runs.
- Risk audit JSONL files persist under `04_nautilus_exec/artifacts/risk_audits/`.
- Canonical orchestration: `orchestrator/autonomous_runner.py`, running in GitHub Actions on `ubuntu-latest` or locally with `LLM_PROVIDER` set to `gemini`, `openai`, `anthropic`, `openrouter`, `ollama`, or zero-cost `rule_based`.
- Devin dependency: removed from the canonical Nautilus loop. `orchestrator/legacy_devin.py` is retained only as optional legacy reference.
- Optional auto-merge: guarded by repository variable `ENABLE_AUTO_MERGE=true`, restricted to same-repository automation-authored PRs, and blocked unless `verify-loop` passes and literal `PAPER_ONLY = True` is verified.
- Mutation boundary for the Nautilus runner: only numeric constants inside `EVOLVE-BLOCK` in `04_nautilus_exec/strategy_candidate.py` are accepted; arbitrary LLM-generated executable code is rejected. This file is separate from the frozen vector-research candidate so Round 2 evidence remains hash-identical.

## Safety constraints

1. Keep `PAPER_ONLY=True` and do not implement live routing.
2. Preserve the one-bar shift in vectorized research and `tests/test_no_leakage.py`.
3. Do not use Freqtrade's backtester; use it only as an operations reference.
4. Inspect installed NautilusTrader v2 stubs before changing execution APIs.
5. Append experiments; do not rewrite historical `EXPERIMENTS.jsonl` rows except during an explicitly documented regeneration.
6. Do not weaken vector-research holdout governance or reuse round-v2 locked evidence for iteration.
