# Loopagent autonomous research program

This file is the standing restart instruction for every Loopagent agent. Agents must follow [AUTONOMY_POLICY.md](AUTONOMY_POLICY.md) and must not pause for human confirmation during normal research iterations, test fixes, auditor runs, commits, or branch pushes.

## Architecture

1. `01_autoresearch_vector/` generates upstream research signals and writes `signals_v1.parquet` (or exactly one superseding `signals_v2.parquet` after a policy-valid invalidation) plus append-only experiment evidence.
2. `02_qlib_rd_loop/` performs Qlib/ML research and writes `ml_signals_v2.parquet` plus append-only experiment evidence.
3. `03_auditor_skfolio/` is the independent hostile gatekeeper. It discovers upstream artifacts from `main` or sibling branches, runs leakage/overfit/portfolio-tail-risk audits, and writes the verdict artifacts.
4. `STATE.md` is the shared current-state memory.
5. `EXPERIMENTS.jsonl` is append-only research evidence; invalid results are corrected by appending invalidation/supersession rows as specified in [AUTONOMY_POLICY.md](AUTONOMY_POLICY.md).
6. `NEXT_HYPOTHESES.md` is the machine-consumable feedback queue for the next Session 1/2 iterations.

## Required autonomous loop

1. Read `STATE.md`, `EXPERIMENTS.jsonl`, and the newest complete machine-readable directive block in `NEXT_HYPOTHESES.md`.
2. Run the next experiment or auditor cycle without asking for permission.
3. For auditor orchestration, run:

   ```bash
   python 03_auditor_skfolio/loop_runner.py
   ```

   Use `--audit-only` only when the orchestrator intentionally wants diagnostics without a fail-closed nonzero exit.
4. On zero approved strategies, consume exactly the three newest remediation directives before mutating strategy parameters or search constraints.
5. Commit and push branch state after every completed iteration so progress is never lost.

## Hard gates

- Future-mutation leakage tests must pass bit-for-bit.
- DSR must be at least `0.95` after exact cumulative trial adjustment.
- PBO must be at most `0.30` across CPCV paths.
- Locked-holdout Sharpe must retain at least 50% of selection-window Sharpe.
- The locked holdout is forbidden for training, selection, CPCV input, or trial comparison.
