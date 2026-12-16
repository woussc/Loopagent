# Loopagent autonomous research program

This file is the standing restart instruction for every Loopagent agent. Agents must follow [AUTONOMY_POLICY.md](AUTONOMY_POLICY.md) and must not pause for human confirmation during normal research iterations, test fixes, auditor runs, execution verification, commits, or branch pushes.

Loopagent is an autonomous quantitative research loop with four coordinated stages:

1. Generate or select the next bounded mutation from `NEXT_HYPOTHESES.md`, using the configured LLM provider or deterministic zero-cost fallback.
2. Validate it with leakage-safe vectorized research and hostile audit gates.
3. Verify execution realism in NautilusTrader under friction stress cases.
4. Commit only verified improvements, discard losers cleanly, append immutable evidence, update `STATE.md`, test, push, and open or update a focused PR when running in GitHub Actions.

Loopagent has two deliberately separate mutation surfaces:

1. `01_autoresearch_vector/strategy_candidate.py` is the vector-research strategy candidate. Its content is evidence-linked to Round 2 and must not be rewritten merely to integrate another module. Only code between `# EVOLVE-BLOCK-START` and `# EVOLVE-BLOCK-END` may be rewritten by the vector loop.
2. `04_nautilus_exec/strategy_candidate.py` is the Nautilus execution-runner parameter candidate. Only numeric constants between `# EVOLVE-BLOCK:START` and `# EVOLVE-BLOCK:END` are accepted there; arbitrary LLM-generated executable code is rejected by AST validation.

`STATE.md` is shared current-state memory, `EXPERIMENTS.jsonl` is append-only evidence, and `NEXT_HYPOTHESES.md` is the machine-consumable feedback queue. Every trial must be logged, including crashes and discards; never rewrite prior rows. Round invalidation is recorded by appending an invalidation or `round_status` event, not by editing history.

## Architecture

1. `01_data/` provides deterministic OHLCV inputs for the scaffold execution loop.
2. `01_autoresearch_vector/` contains the frozen vector evaluator, data loader, structural mutation loop, and vector candidate. It generates `signals_v1.parquet` or exactly one policy-valid superseding `signals_v2.parquet` plus append-only experiment evidence.
3. `02_research/` is the vectorized no-lookahead reference backtest; weights are shifted one bar.
4. `02_qlib_rd_loop/` performs Qlib/ML research and writes `ml_signals_v2.parquet` plus append-only experiment evidence when that upstream branch is merged.
5. `03_auditor_skfolio/` is the independent hostile gatekeeper. It discovers upstream artifacts from `main` or sibling branches, runs leakage/overfit/portfolio-tail-risk audits, and writes verdict artifacts.
6. `04_nautilus_exec/` verifies event-driven execution realism and controlled-autonomy risk guardrails.
7. `orchestrator/` is the provider-agnostic autonomous runner and ledger verifier.

## Standing autonomy rule

1. Preserve Round 1 rows in append-only `EXPERIMENTS.jsonl`; they are marked invalidated by the appended `round_status` event with `status: invalidated_methodology_bug`, and they continue counting in cumulative `N_trials`.
2. Whenever CI or review finds a data-integrity, timing, or leakage bug, the operator is pre-authorized to fix it, run at most one superseding holdout evaluation in the corrected vector round, commit, and push without waiting for confirmation. Never exceed two holdout evaluations for any one round and never reopen the same invalidated candidate repeatedly.
3. Never pause to ask permission on code fixes, merge-conflict resolutions, or hypothesis selection. Read `NEXT_HYPOTHESES.md` if present, run authorized iterations until validation improves and passes stability checks or a hard stop is reached, update `STATE.md`, push to the PR branch, and stop only when CI and review are green.
4. Keep `PAPER_ONLY=True`; live order routing is forbidden. Do not commit or expose credentials. Do not weaken leakage, risk, audit, or CI gates.

## Required autonomous loop

1. Read `AUTONOMY_POLICY.md`, `STATE.md`, `EXPERIMENTS.jsonl`, and the newest complete machine-readable directive block in `NEXT_HYPOTHESES.md`.
2. Run the next experiment, execution verification, or auditor cycle without asking for permission.
3. For auditor orchestration, run `python 03_auditor_skfolio/loop_runner.py`; use `--audit-only` only when diagnostics are intentionally requested without a fail-closed nonzero exit.
4. On valid zero-approved-strategy audits, consume exactly the three newest remediation directives before mutating strategy parameters or search constraints.
5. Commit and push branch state after every completed iteration so progress is never lost.

## Vector research architecture

1. `01_autoresearch_vector/evaluator.py` is frozen. It owns the only valid measurement of IS, validation, costs, execution lag, stability, and the locked holdout.
2. The vector locked holdout (`2024-12-01` through `2026-12-01`) is forbidden during iteration. It may be run exactly once per research round after that round's final keep/discard decision.
3. Round 2 evidence is frozen. Normal iteration and CI smoke tests must never consume the round-v3 holdout.

### Vector resume procedure

1. `git status`; if the vector candidate has uncommitted changes from an interrupted trial, run `git checkout -- 01_autoresearch_vector/strategy_candidate.py` unless the user explicitly says those edits are precious.
2. Read `STATE.md` and every row of `EXPERIMENTS.jsonl`.
3. Verify `python -m py_compile 01_autoresearch_vector/*.py`.
4. Load data with `python 01_autoresearch_vector/data_loader.py`; cached parquet files are authoritative unless corrupted.
5. Continue at the next untested vector hypothesis in `STATE.md`; do not repeat a rejected hypothesis unless materially different.
6. For standalone iteration, use `python -m 01_autoresearch_vector.run_loop --iterations 10 --llm-provider none`. The iteration count is additional trials. Use another provider only when its required API key or local Ollama service is already configured.

### Vector iteration protocol

1. Worker A proposes a hypothesis and rewrites only the vector candidate's hyphenated EVOLVE block. The default programmatic `--llm-provider none` mode searches only low-degree structural templates: cross-asset trend plus cash/IEF canary, low-turnover monthly inverse-volatility parity, and vol-targeted defensive parity. Do not return to the over-parameterized intraday/AVWAP neighborhood diagnosed in `NEXT_HYPOTHESES.md`.
2. Worker B is hostile. Run the static audit, future-mutation leakage probe, evaluator-control audit, validation metric gate, realistic cost check, and parameter-neighbor stability check.
3. Evaluate with frozen windows only: IS `2015-01-01` to `2022-12-31`; validation `2023-01-01` to `2024-11-30`.
4. Keep only when validation Sharpe improves over the incumbent **and** the hostile audit passes **and** worst adjacent-parameter Sharpe drop is at most 40%.
5. On keep: update `STATE.md`, append the experiment row, and commit the candidate plus state files.
6. On discard/crash: restore with `git checkout -- 01_autoresearch_vector/strategy_candidate.py`, append the experiment row with a precise failure reason, and clear transient `/tmp/loop_*` files.
7. Every five iterations: summarize failures in `STATE.md`, prune dead-end hypotheses, refresh the next five hypotheses, commit, and push the branch so progress is never lost.

### Vector experiment row schema

Required keys for new vector rows: `experiment_id`, `round`, `status`, `timestamp`, `session`, `branch`, `hypothesis`, `N_trials_cumulative`, `IS_Sharpe`, `Val_Sharpe`, `MaxDD`, `turnover`, `keep_or_discard`, `failure_reason`, `params`, `structure`, `mutation_provider`, `stability_worst_drop`, `base_commit`, `candidate_sha256`. `base_commit` is the pre-trial revision; `candidate_sha256` identifies the exact tested candidate content because a commit cannot self-reference its own hash.

### Vector finalization

1. Freeze the surviving candidate only when the operator intentionally passes `--finalize` to `python -m 01_autoresearch_vector.run_loop` or `finalize_round=True` internally.
2. Run the evaluator's locked-holdout path exactly once for the active round. Normal iteration and CI smoke tests must never consume the holdout.
3. Write `results/signals_<round>.parquet`, round-suffixed quantstats HTML tearsheets for validation and locked holdout, and `REPORT.md` with metrics, Monte Carlo bust probability, costs, lag, and failure analysis.
4. Commit and push every artifact, then open/update the PR to `main`.

## Hard gates

- Future-mutation leakage tests must pass bit-for-bit.
- DSR must be at least `0.95` after exact cumulative trial adjustment.
- PBO must be at most `0.30` across CPCV paths.
- Locked-holdout Sharpe must retain at least 50% of selection-window Sharpe for upstream signal audits.
- The 2-tick delayed-fill Nautilus stress case must complete with positive finite event-driven Sharpe and nonzero fills.
- The locked holdout is forbidden for training, selection, CPCV input, or trial comparison.

The autonomous runner stops before mutation once all success gates pass or after more than 500 cumulative trials without such a pass. Research remains paper-only unless a future explicit human decision changes that contract.
