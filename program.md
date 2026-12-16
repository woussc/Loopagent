# Loopagent Program

This file is the standing restart instruction for every Loopagent agent. Agents must follow [AUTONOMY_POLICY.md](AUTONOMY_POLICY.md) and must not pause for human confirmation during normal research iterations, test fixes, auditor runs, execution verification, commits, or branch pushes.

Loopagent is an autonomous quantitative research loop with four coordinated stages:

1. Generate or select the next bounded mutation from `NEXT_HYPOTHESES.md`, using the configured LLM provider or the deterministic zero-cost `rule_based` fallback.
2. Validate it with leakage-safe vectorized research and hostile audit gates.
3. Verify execution realism in NautilusTrader under 0-tick, 1-tick, and 2-tick delayed/2x-fee stress cases.
4. Commit only winning diffs, discard losers cleanly, append immutable evidence to `EXPERIMENTS.jsonl`, update `STATE.md`, test, push, and open or update a focused PR when running in GitHub Actions.

## Architecture

1. `01_data/` provides deterministic OHLCV inputs for the scaffold execution loop.
2. `01_autoresearch_vector/` contains the bounded `EVOLVE-BLOCK` candidate mutated by the autonomous runner and, on the upstream research branch, generates `signals_v1.parquet` or exactly one policy-valid superseding `signals_v2.parquet` plus append-only experiment evidence.
3. `02_research/` is the vectorized no-lookahead reference backtest; weights are shifted one bar.
4. `02_qlib_rd_loop/` performs Qlib/ML research and writes `ml_signals_v2.parquet` plus append-only experiment evidence when that upstream branch is merged.
5. `03_auditor_skfolio/` is the independent hostile gatekeeper. It discovers upstream artifacts from `main` or sibling branches, runs leakage/overfit/portfolio-tail-risk audits, and writes verdict artifacts.
6. `04_nautilus_exec/` verifies event-driven execution realism and controlled-autonomy risk guardrails.
7. `orchestrator/` is the provider-agnostic autonomous runner and ledger verifier.
8. `STATE.md` is shared current-state memory, `EXPERIMENTS.jsonl` is append-only evidence, and `NEXT_HYPOTHESES.md` is the machine-consumable feedback queue.

## Required autonomous loop

1. Read `AUTONOMY_POLICY.md`, `STATE.md`, `EXPERIMENTS.jsonl`, and the newest complete machine-readable directive block in `NEXT_HYPOTHESES.md`.
2. Run the next experiment, execution verification, or auditor cycle without asking for permission.
3. For auditor orchestration, run:

   ```bash
   python 03_auditor_skfolio/loop_runner.py
   ```

   Use `--audit-only` only when the orchestrator intentionally wants diagnostics without a fail-closed nonzero exit.
4. On valid zero-approved-strategy audits, consume exactly the three newest remediation directives before mutating strategy parameters or search constraints.
5. Commit and push branch state after every completed iteration so progress is never lost.

## Hard gates

- Future-mutation leakage tests must pass bit-for-bit.
- DSR must be at least `0.95` after exact cumulative trial adjustment.
- PBO must be at most `0.30` across CPCV paths.
- Locked-holdout Sharpe must retain at least 50% of selection-window Sharpe for upstream signal audits.
- The 2-tick delayed-fill Nautilus stress case must complete with positive finite event-driven Sharpe and nonzero fills.
- The locked holdout is forbidden for training, selection, CPCV input, or trial comparison.

The autonomous runner stops before mutation once all success gates pass or after more than 500 cumulative trials without such a pass. Research remains paper-only unless a future human decision explicitly changes that contract.
