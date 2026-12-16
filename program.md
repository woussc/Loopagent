# Loopagent autonomous research program

This file is the standing restart instruction for any future session. Do not ask for permission to continue the loop once it has begun; resume from the repository state and run until the user interrupts or the session's required iteration count is complete.

## Immutable architecture

1. `01_autoresearch_vector/evaluator.py` is frozen. It owns the only valid measurement of IS, validation, costs, execution lag, stability, and the locked holdout.
2. `01_autoresearch_vector/strategy_candidate.py` is the single mutable strategy file. Only code between `# EVOLVE-BLOCK-START` and `# EVOLVE-BLOCK-END` may be rewritten by the loop.
3. `STATE.md` is the current memory of best metrics, bottlenecks, next hypotheses, checkpoints, and last commit.
4. `EXPERIMENTS.jsonl` is append-only. Every trial must be logged, including crashes and discards; never rewrite prior rows. Round invalidation is recorded by appending a `round_status` event, not by editing history.
5. The locked holdout (`2024-12-01` through `2026-12-01`) is forbidden during iteration. It may be run exactly once per research round after that round's final keep/discard decision.

## Standing autonomy rule

1. Preserve Round 1 rows in append-only `EXPERIMENTS.jsonl`; they are marked invalidated by the appended `round_status` event with `status: invalidated_methodology_bug`, and they continue counting in cumulative `N_trials`.
2. Whenever CI or Devin Review finds a data-integrity, timing, or leakage bug, the operator is pre-authorized to fix it, run at most one superseding holdout evaluation in the corrected round, commit, and push without waiting for confirmation. Never exceed two holdout evaluations for any one round.
3. Never pause to ask permission on code fixes, merge-conflict resolutions, or hypothesis selection. Read `NEXT_HYPOTHESES.md` if present, run up to 10 further iterations until validation Sharpe improves and passes stability checks, update `STATE.md`, push to the PR branch, and stop only when CI and Devin Review are green.

## Resume procedure

1. `git status`; if the candidate has uncommitted changes from an interrupted trial, run `git checkout -- 01_autoresearch_vector/strategy_candidate.py` unless the user explicitly says those edits are precious.
2. Read `STATE.md` and every row of `EXPERIMENTS.jsonl`.
3. Verify `python -m py_compile 01_autoresearch_vector/evaluator.py 01_autoresearch_vector/strategy_candidate.py`.
4. Load data with `python 01_autoresearch_vector/data_loader.py`; cached parquet files are authoritative unless corrupted.
5. Continue at the next untested hypothesis in `STATE.md`; do not repeat a rejected hypothesis unless materially different.

## Iteration protocol

1. Worker A proposes a hypothesis and rewrites only the candidate EVOLVE-BLOCK. Cover cross-sectional momentum, weekly-AVWAP/trend, vol-targeted carry proxies, mean reversion, and regime filters. Exploit the best kept incumbent after broad exploration.
2. Worker B is hostile. Run the static audit, future-mutation leakage probe, evaluator-control audit, validation metric gate, realistic cost check, and parameter-neighbor stability check.
3. Evaluate with frozen windows only:
   - IS: `2015-01-01` to `2022-12-31`
   - Validation: `2023-01-01` to `2024-11-30`
4. Keep only when validation Sharpe improves over the incumbent **and** the hostile audit passes **and** worst adjacent-parameter Sharpe drop is at most 40%.
5. On keep: update `STATE.md`, append the experiment row, and commit the candidate plus state files.
6. On discard/crash: restore with `git checkout -- 01_autoresearch_vector/strategy_candidate.py`, append the experiment row with a precise failure reason, and clear transient `/tmp/loop_*` files.
7. Every five iterations: summarize failures in `STATE.md`, prune dead-end hypotheses, refresh the next five hypotheses, commit, and push the branch so progress is never lost.

## Experiment row schema

Required keys: `experiment_id`, `round`, `status`, `timestamp`, `session`, `branch`, `hypothesis`, `N_trials_cumulative`, `IS_Sharpe`, `Val_Sharpe`, `MaxDD`, `turnover`, `keep_or_discard`, `failure_reason`, `params`, `stability_worst_drop`, `base_commit`, `candidate_sha256`. `base_commit` is the pre-trial revision; `candidate_sha256` identifies the exact tested candidate content because a commit cannot self-reference its own hash.

## Finalization

After the requested number of iterations:

1. Freeze the surviving candidate.
2. Run the evaluator's locked-holdout path exactly once for the active round.
3. Write `results/signals_<round>.parquet`, round-suffixed quantstats HTML tearsheets for validation and locked holdout, and `REPORT.md` with metrics, Monte Carlo bust probability, costs, lag, and failure analysis.
4. Commit and push every artifact, then open/update the PR to `main`.
