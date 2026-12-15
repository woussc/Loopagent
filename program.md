# Loopagent autonomous research program

This file is the standing restart instruction for any future session. Do not ask for permission to continue the loop once it has begun; resume from the repository state and run until the user interrupts or the session's required iteration count is complete.

## Immutable architecture

1. `01_autoresearch_vector/evaluator.py` is frozen. It owns the only valid measurement of IS, validation, costs, execution lag, stability, and the locked holdout.
2. `01_autoresearch_vector/strategy_candidate.py` is the single mutable strategy file. Only code between `# EVOLVE-BLOCK-START` and `# EVOLVE-BLOCK-END` may be rewritten by the loop.
3. `STATE.md` is the current memory of best metrics, bottlenecks, next hypotheses, checkpoints, and last commit.
4. `EXPERIMENTS.jsonl` is append-only. Every trial must be logged, including crashes and discards.
5. The locked holdout (`2024-12-01` through `2026-12-01`) is forbidden during iteration. It may be run exactly once after the final keep/discard decision.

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

Required keys: `experiment_id`, `timestamp`, `session`, `branch`, `hypothesis`, `N_trials_cumulative`, `IS_Sharpe`, `Val_Sharpe`, `MaxDD`, `turnover`, `keep_or_discard`, `failure_reason`, `params`, `stability_worst_drop`, `commit`.

## Finalization

After the requested number of iterations:

1. Freeze the surviving candidate.
2. Run `python 01_autoresearch_vector/evaluator.py --final-holdout` exactly once.
3. Write `results/signals_v1.parquet`, quantstats HTML tearsheets for validation and locked holdout, and `REPORT.md` with metrics, Monte Carlo bust probability, costs, lag, and failure analysis.
4. Commit and push every artifact, then open/update the PR to `main`.
