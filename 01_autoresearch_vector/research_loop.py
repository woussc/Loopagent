"""Autonomous keep/discard research loop for 01_autoresearch_vector.

Uses a multiprocessing worker pool because child Devin sessions are not assumed
in this execution tier: Worker A proposes/codes candidates; Worker B performs
hostile static, control, and future-mutation audits in parallel.
"""

from __future__ import annotations

import argparse
import glob
import hashlib
import json
import multiprocessing as mp
import os
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
REPO_ROOT = ROOT.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import auditor  # noqa: E402
import evaluator  # noqa: E402
import mutation_engine  # noqa: E402

def detect_branch() -> str:
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"],
            cwd=REPO_ROOT,
            check=True,
            text=True,
            capture_output=True,
        )
        branch = result.stdout.strip()
        return branch if branch and branch != "HEAD" else "standalone"
    except Exception:
        return "standalone"


SESSION_ID = os.environ.get("LOOPAGENT_SESSION_ID", "standalone")
BRANCH = os.environ.get("LOOPAGENT_BRANCH") or detect_branch()
CANDIDATE_PATH = ROOT / "strategy_candidate.py"
STATE_PATH = REPO_ROOT / "STATE.md"
EXPERIMENTS_PATH = REPO_ROOT / "EXPERIMENTS.jsonl"
RESULTS_DIR = ROOT / "results"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def run_git(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", *args],
        cwd=REPO_ROOT,
        check=check,
        text=True,
        capture_output=True,
    )


def current_commit() -> str:
    try:
        return run_git("rev-parse", "--short", "HEAD").stdout.strip()
    except Exception:
        return "unknown"


def commit_paths(paths: list[str], message: str) -> str:
    run_git("add", *paths)
    diff = run_git("diff", "--cached", "--quiet", check=False)
    if diff.returncode == 0:
        return current_commit()
    run_git("commit", "-m", message)
    return current_commit()


def push_branch() -> None:
    subprocess.run(["git", "push", "-u", "origin", BRANCH], cwd=REPO_ROOT, check=False, capture_output=True, text=True)


def read_experiments() -> list[dict]:
    rows = []
    if not EXPERIMENTS_PATH.exists():
        return rows
    for line in EXPERIMENTS_PATH.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            rows.append({"event": "corrupt_line", "raw": line})
    return rows


def append_experiment(row: dict) -> None:
    with EXPERIMENTS_PATH.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, sort_keys=True, default=str) + "\n")


TRIAL_ID_RE = re.compile(r"^v\d+-trial-\d+$")


def trial_rows(rows: list[dict]) -> list[dict]:
    return [r for r in rows if TRIAL_ID_RE.match(str(r.get("experiment_id", "")))]


def current_round_label(rows: list[dict]) -> str:
    terminal_rounds = set(evaluator.completed_round_numbers())
    for row in rows:
        if row.get("event") == "round_status" and row.get("status") == "invalidated_methodology_bug":
            match = re.fullmatch(r"v(\d+)", str(row.get("round", "")))
            if match:
                terminal_rounds.add(int(match.group(1)))
    return f"v{max(terminal_rounds) + 1}" if terminal_rounds else "v1"


def round_trial_rows(rows: list[dict], round_label: str) -> list[dict]:
    return [r for r in trial_rows(rows) if str(r.get("experiment_id", "")).startswith(f"{round_label}-trial-")]


def worker_a(task_payload: dict) -> dict:
    import mutation_providers

    return mutation_providers.propose_with_provider(
        task_payload.get("llm_provider", "none"),
        task_payload["trial_index"],
        task_payload.get("prior_rows", []),
        seed=task_payload.get("seed", 734),
    )


def worker_b(task_payload: dict) -> dict:
    import auditor

    return auditor.audit_worker(task_payload["task"], task_payload.get("payload"))


def clear_tmp_loop_files() -> None:
    patterns = ["/tmp/loop_*", str(Path(tempfile.gettempdir()) / "loop_*")]
    for pattern in patterns:
        for name in glob.glob(pattern):
            path = Path(name)
            try:
                if path.is_file() or path.is_symlink():
                    path.unlink(missing_ok=True)
            except OSError:
                pass


def metric_snapshot(evaluation: dict) -> dict:
    return {
        "IS_Sharpe": float(evaluation["is"]["Sharpe"]),
        "Val_Sharpe": float(evaluation["validation"]["Sharpe"]),
        "MaxDD": float(evaluation["validation"]["MaxDD"]),
        "turnover": float(evaluation["validation"]["turnover"]),
    }


def summarize_failures(rows: list[dict]) -> list[str]:
    counts: dict[str, int] = {}
    for row in trial_rows(rows):
        if row.get("keep_or_discard") == "keep":
            continue
        reason = str(row.get("failure_reason", "unknown"))
        key = reason.split(";")[0][:110] or "unknown"
        if key == "unknown rejection":
            key = "harness empty-reason bug false rejection (corrected at trial 16)"
        counts[key] = counts.get(key, 0) + 1
    return [f"{k} ({v}x)" for k, v in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:5]] or ["none yet"]


def next_hypotheses(rows: list[dict]) -> list[str]:
    proposals = []
    hypothetical_rows = list(rows)
    start = len(trial_rows(rows))
    round_label = current_round_label(rows)
    for i in range(start, start + 5):
        try:
            proposal = mutation_engine.propose_structural_candidate(i, hypothetical_rows, seed=734)
            proposals.append(proposal["hypothesis"])
            hypothetical_rows.append(
                {
                    "experiment_id": f"{round_label}-hypothetical-{i}",
                    "round": round_label,
                    "structure": proposal.get("structure"),
                    "keep_or_discard": "discard",
                    "Val_Sharpe": -999.0,
                }
            )
        except Exception:
            proposals.append("repair mutation engine before continuing")
    return proposals[:5]


def write_state(best: dict | None, rows: list[dict], checkpoint_note: str = "") -> None:
    trials = trial_rows(rows)
    if best:
        metrics = metric_snapshot(best["evaluation"])
        best_lines = [
            f"- Best experiment: `{best['experiment_id']}` — {best['hypothesis']}",
            f"- IS Sharpe: {metrics['IS_Sharpe']:.3f}",
            f"- Validation Sharpe: {metrics['Val_Sharpe']:.3f}",
            f"- Validation MaxDD: {metrics['MaxDD']:.2%}",
            f"- Validation annual one-way turnover: {metrics['turnover']:.2f}x",
        ]
    else:
        best_lines = ["- No surviving strategy yet."]
    failures = summarize_failures(rows)
    hypotheses = next_hypotheses(rows)
    text = f"""# Loopagent State

## Current best metrics

{chr(10).join(best_lines)}
- Trials completed in vector loop: {len(trials)}
- Last commit hash: `{current_commit()}`
- Active branch: `{BRANCH}`

## Active bottlenecks

{chr(10).join('- ' + x for x in failures)}
- Validation sample is short; parameter-neighbor instability and turnover are the main rejection causes.
- Carry is only a total-return/volatility proxy because no financing, yield, or term-structure feed is in scope.

## Next 5 untested hypotheses

{chr(10).join(f'{i+1}. {x}' for i, x in enumerate(hypotheses))}

## Self-review checkpoint

{checkpoint_note or 'No checkpoint reached yet.'}

## Locked holdout control

`2024-12-01` through `2026-12-01` is forbidden during iteration. No trial may train, select, or validate on it; each research round may consume it once only after selection is frozen.
"""
    STATE_PATH.write_text(text, encoding="utf-8")


def restore_candidate() -> None:
    run_git("checkout", "--", "01_autoresearch_vector/strategy_candidate.py", check=False)


def run_audits(pool: mp.pool.Pool, data: dict[str, pd.DataFrame]) -> dict:
    jobs = [
        {"task": "static", "payload": None},
        {"task": "future_mutation", "payload": data},
        {"task": "controls", "payload": None},
    ]
    audits = pool.map(worker_b, jobs)
    return auditor.combine_audits(*audits)


def evaluate_trial(
    pool: mp.pool.Pool,
    data: dict[str, pd.DataFrame],
    trial_index: int,
    rows: list[dict],
    llm_provider: str = "none",
) -> dict:
    try:
        proposal = pool.apply(
            worker_a,
            ({"trial_index": trial_index, "prior_rows": rows, "seed": 734, "llm_provider": llm_provider},),
        )
    except Exception as exc:
        reason = f"mutation provider exception: {type(exc).__name__}: {exc}"
        return {
            "params": {},
            "hypothesis": f"{llm_provider} mutation proposal failed",
            "structure": None,
            "source": "",
            "mutation_provider": llm_provider,
            "audit": {"pass": False, "failure_reasons": [reason], "audits": []},
            "evaluation": None,
            "eval_failure": "",
        }
    CANDIDATE_PATH.write_text(proposal["source"], encoding="utf-8")
    audit = run_audits(pool, data)
    try:
        evaluation = evaluator.evaluate_current_candidate(data, include_stability=True)
        eval_failure = ""
    except Exception as exc:
        evaluation = None
        eval_failure = f"evaluation exception: {type(exc).__name__}: {exc}"
    return {**proposal, "mutation_provider": llm_provider, "audit": audit, "evaluation": evaluation, "eval_failure": eval_failure}


def experiment_row(
    trial_index: int,
    trial: dict,
    status: str,
    failure_reason: str,
    commit_before: str,
    round_label: str,
) -> dict:
    base = {
        "experiment_id": f"{round_label}-trial-{trial_index + 1:03d}",
        "round": round_label,
        "status": "active",
        "timestamp": utc_now(),
        "session": SESSION_ID,
        "branch": BRANCH,
        "hypothesis": trial["hypothesis"],
        "N_trials_cumulative": trial_index if status == "crash" else trial_index + 1,
        "IS_Sharpe": None,
        "Val_Sharpe": None,
        "MaxDD": None,
        "turnover": None,
        "keep_or_discard": status,
        "failure_reason": failure_reason,
        "params": trial["params"],
        "structure": trial.get("structure"),
        "mutation_provider": trial.get("mutation_provider"),
        "stability_worst_drop": None,
        "base_commit": commit_before,
        "candidate_sha256": hashlib.sha256(trial["source"].encode("utf-8")).hexdigest(),
    }
    if trial.get("evaluation"):
        ev = trial["evaluation"]
        base.update(metric_snapshot(ev))
        base["stability_worst_drop"] = float(ev["stability"]["worst_sharpe_drop"])
    return base


MIN_IS_SHARPE = 0.70


def rejection_reasons(trial: dict, best_val: float) -> list[str]:
    reasons = list(trial["audit"].get("failure_reasons", []))
    if not trial.get("evaluation"):
        if trial.get("eval_failure"):
            reasons.append(trial["eval_failure"])
        return reasons or ["evaluation unavailable before keep/discard gate"]
    ev = trial["evaluation"]
    is_sharpe = float(ev["in_sample"]["Sharpe"])
    val = float(ev["validation"]["Sharpe"])
    if is_sharpe < MIN_IS_SHARPE:
        reasons.append(f"in-sample Sharpe {is_sharpe:.3f} below VUCA floor {MIN_IS_SHARPE:.2f}")
    if val <= best_val + 1e-12:
        reasons.append(f"validation Sharpe {val:.3f} did not improve incumbent {best_val:.3f}")
    if not ev["stability"]["pass"]:
        reasons.append(f"parameter-neighbor Sharpe drop {ev['stability']['worst_sharpe_drop']:.1%} exceeds 40%")
    return reasons


def write_parquet_signals(signals: pd.DataFrame, round_label: str) -> Path:
    path = RESULTS_DIR / f"signals_{round_label}.parquet"
    path.parent.mkdir(parents=True, exist_ok=True)
    signals.to_parquet(path)
    return path


def pct(x: float) -> str:
    return f"{x:.2%}"


def final_report(best: dict, rows: list[dict], locked_eval: dict, mc: dict, round_label: str) -> str:
    ev = best["evaluation"]
    is_m = metric_snapshot(ev)
    val_m = is_m.copy()
    locked = locked_eval["locked"]
    kept = sum(1 for r in trial_rows(rows) if r.get("keep_or_discard") == "keep")
    discarded = sum(1 for r in trial_rows(rows) if r.get("keep_or_discard") != "keep")
    failures = summarize_failures(rows)
    final_name = evaluator.final_result_path(round_label).name
    return f"""# Autoresearch Vector Report

## Final surviving hypothesis

`{best['experiment_id']}` — {best['hypothesis']}

## Round governance

- Active round: `{round_label}`. Round 1 is invalidated for methodology bugs; its rows are preserved append-only and still count in cumulative trial numbering.
- Round 2 corrections: target-percent sizing uses prior valuations rather than same-session ETF opens, flagged bad ticks are non-tradable, and non-tradable/pre-listing series are excluded before signal ranking and cross-sectional scoring.
- Locked holdout use: round 1 consumed one run and round 2 consumed exactly one superseding run after selection was frozen; no holdout rows were used for iteration.

## Metrics

| Window | Sharpe | Max drawdown | CAGR | Total return | Annual one-way turnover |
|---|---:|---:|---:|---:|---:|
| In-sample 2015-01-01..2022-12-31 | {ev['is']['Sharpe']:.3f} | {pct(ev['is']['MaxDD'])} | {pct(ev['is']['CAGR'])} | {pct(ev['is']['total_return'])} | {ev['is']['turnover']:.2f}x |
| Validation 2023-01-01..2024-11-30 | {ev['validation']['Sharpe']:.3f} | {pct(ev['validation']['MaxDD'])} | {pct(ev['validation']['CAGR'])} | {pct(ev['validation']['total_return'])} | {ev['validation']['turnover']:.2f}x |
| Locked 2024-12-01..2026-12-01 (single final run) | {locked['Sharpe']:.3f} | {pct(locked['MaxDD'])} | {pct(locked['CAGR'])} | {pct(locked['total_return'])} | {locked['turnover']:.2f}x |

## Risk and execution controls

- Execution: end-of-day weights shifted by exactly one bar and filled at next open.
- Costs: 10 bps per ETF trade and 20 bps per crypto spot trade.
- Parameter-neighbor worst in-sample Sharpe drop: {ev['stability']['worst_sharpe_drop']:.2%} across {ev['stability']['neighbors_tested']} adjacent variants.
- Monte Carlo bust probability at -25% drawdown threshold: {mc['bust_probability']:.2%}; mean simulated max drawdown {pct(mc['maxdd_mean'])}; 95th percentile {pct(mc['maxdd_p95'])}.
- Future-data audit: static forbidden-token scan plus future-mutation probe; final incumbent passed both.

## Experiment account

- Trials completed: {len(trial_rows(rows))}; kept {kept}; discarded/crashed {discarded}.
- Principal failure modes: {'; '.join(failures)}.
- Harness note: the first 15 rows marked `unknown rejection` were false rejections caused by a one-line keep-gate bug. The rows were preserved append-only; the best eligible trial was re-evaluated and reinstated as trial 16 before 15 additional autonomous iterations.

## Artifacts

- `signals_{round_label}.parquet`: final causal end-of-day target weights.
- `tearsheet_validation_{round_label}.html` and `tearsheet_locked_holdout_{round_label}.html`: quantstats reports.
- `{final_name}`: machine-readable metrics.
- `data_quality.json`: per-symbol cache and bad-tick report.

## Known limitations

Carry is a proxy from risk-adjusted total return because financing rates, yields, and crypto borrow/term-structure data are outside this session's public data universe. The mixed ETF/crypto panel uses ETF-open sessions; crypto weekend movement enters at the next session. This is a research backtest, not a live-trading mandate.
"""


def finalize(best: dict, rows: list[dict], round_label: str) -> dict:
    candidate_source = CANDIDATE_PATH.read_text(encoding="utf-8")
    import strategy_candidate

    if "# EVOLVE-BLOCK-START" not in candidate_source:
        raise RuntimeError("candidate missing EVOLVE block before finalization")

    locked_pack = evaluator.run_locked_holdout(round_label=round_label)
    locked_eval = {"locked": locked_pack["locked"]}
    full_signals = locked_pack["signals"]
    write_parquet_signals(full_signals, round_label)

    evaluator.write_tearsheet(best["evaluation"]["validation"]["returns"], RESULTS_DIR / f"tearsheet_validation_{round_label}.html", "Loopagent validation tearsheet")
    evaluator.write_tearsheet(locked_eval["locked"]["returns"], RESULTS_DIR / f"tearsheet_locked_holdout_{round_label}.html", "Loopagent locked holdout tearsheet")
    mc = evaluator.monte_carlo_summary(locked_eval["locked"]["returns"])

    machine = {
        "best_experiment": best["experiment_id"],
        "hypothesis": best["hypothesis"],
        "params": best["params"],
        "is": evaluator._clean_metric_result(best["evaluation"]["is"]),
        "validation": evaluator._clean_metric_result(best["evaluation"]["validation"]),
        "locked": evaluator._clean_metric_result(locked_eval["locked"]),
        "stability": {k: v for k, v in best["evaluation"]["stability"].items() if k != "rows"},
        "monte_carlo": mc,
    }
    evaluator.write_json_result(machine, evaluator.final_result_path(round_label))
    (RESULTS_DIR / "REPORT.md").write_text(final_report(best, rows, locked_eval, mc, round_label), encoding="utf-8")
    return machine


def resume_incumbent(rows: list[dict], data: dict[str, pd.DataFrame]) -> dict | None:
    round_label = current_round_label(rows)
    kept = [
        r
        for r in round_trial_rows(rows, round_label)
        if r.get("keep_or_discard") == "keep" and isinstance(r.get("params"), dict)
    ]
    if not kept:
        return None
    best_row = max(kept, key=lambda r: float(r.get("Val_Sharpe", -np.inf)))
    evaluation = evaluator.evaluate_current_candidate(data, include_stability=True)
    return {
        "experiment_id": best_row["experiment_id"],
        "hypothesis": best_row.get("hypothesis", "resumed incumbent"),
        "params": best_row["params"],
        "evaluation": evaluation,
    }


def autonomous_loop(
    iterations: int,
    refresh: bool = False,
    llm_provider: str = "none",
    finalize_round: bool = False,
) -> dict:
    rows = read_experiments()
    round_label = current_round_label(rows)
    if evaluator.final_result_path(round_label).exists():
        raise RuntimeError(
            f"round {round_label} is finalized and its locked holdout is consumed; "
            "start a new research round instead of appending trials"
        )
    os.environ.setdefault("NUMBA_DISABLE_JIT", "0")
    data = evaluator.data_loader.load_universe_panel(
        start=evaluator.IS_START, end=evaluator.VAL_END, refresh=refresh
    )
    existing_trials = trial_rows(rows)
    start_index = len(existing_trials)

    best = resume_incumbent(rows, data)
    kept_rows = [r for r in round_trial_rows(rows, round_label) if r.get("keep_or_discard") == "keep"]
    best_val = -np.inf
    if kept_rows:
        best_val = max(float(r.get("Val_Sharpe", -np.inf)) for r in kept_rows)

    pool = mp.Pool(processes=3)
    completed = start_index
    try:
        for trial_index in range(start_index, iterations):
            commit_before = current_commit()
            trial = evaluate_trial(pool, data, trial_index, rows, llm_provider=llm_provider)
            clear_tmp_loop_files()

            if best is None:
                hurdle = -np.inf if not kept_rows else best_val
            else:
                hurdle = float(best["evaluation"]["validation"]["Sharpe"])
            reasons = rejection_reasons(trial, hurdle)
            ev = trial.get("evaluation")
            can_keep = bool(ev) and not reasons

            if can_keep:
                status = "keep"
                failure_reason = ""
                best = {
                    "experiment_id": f"{round_label}-trial-{trial_index + 1:03d}",
                    "hypothesis": trial["hypothesis"],
                    "params": trial["params"],
                    "evaluation": ev,
                }
            else:
                status = "discard" if ev else "crash"
                failure_reason = "; ".join(reasons)
                restore_candidate()

            rows.append(experiment_row(trial_index, trial, status, failure_reason, commit_before, round_label))
            checkpoint = ""
            if (trial_index + 1) % 5 == 0 or trial_index + 1 == iterations:
                checkpoint = (
                    f"Checkpoint after {trial_index + 1} trials: "
                    f"{sum(1 for r in trial_rows(rows) if r.get('keep_or_discard') == 'keep')} kept; "
                    f"dominant failures: {'; '.join(summarize_failures(rows))}."
                )
            write_state(best, rows, checkpoint)
            append_experiment(rows[-1])

            if status == "keep":
                commit_paths(
                    [
                        "01_autoresearch_vector/strategy_candidate.py",
                        "STATE.md",
                        "EXPERIMENTS.jsonl",
                    ],
                    f"Keep autoresearch trial {trial_index + 1}: validation Sharpe {ev['validation']['Sharpe']:.3f}",
                )
            else:
                commit_paths(
                    ["STATE.md", "EXPERIMENTS.jsonl"],
                    f"Log discarded autoresearch trial {trial_index + 1}",
                )
            completed = trial_index + 1

            if (trial_index + 1) % 5 == 0:
                push_branch()
    finally:
        pool.close()
        pool.join()

    if best is None:
        restore_candidate()
        write_state(None, rows, "No candidate survived; locked holdout not consumed.")
        commit_paths(["STATE.md"], "Record autoresearch round without survivor")
        push_branch()
        return {"best": None, "rows": rows, "final": None, "final_commit": current_commit(), "completed": completed}

    # Iteration-only runs are the default for headless/local automation.  The
    # locked holdout is consumed only when finalize_round is explicitly true.
    restore_candidate()
    if not finalize_round:
        write_state(best, rows, "Iteration checkpoint complete; locked holdout not consumed.")
        checkpoint_commit = commit_paths(["STATE.md"], "Checkpoint autoresearch vector iteration state")
        push_branch()
        return {"best": best, "rows": rows, "final": None, "final_commit": checkpoint_commit, "completed": completed}

    final_machine = finalize(best, rows, round_label)
    write_state(best, rows, "Finalized after locked-holdout single run; see 01_autoresearch_vector/results/REPORT.md.")
    final_commit = commit_paths(
        [
            "STATE.md",
            "EXPERIMENTS.jsonl",
            f"01_autoresearch_vector/results/signals_{round_label}.parquet",
            f"01_autoresearch_vector/results/tearsheet_validation_{round_label}.html",
            f"01_autoresearch_vector/results/tearsheet_locked_holdout_{round_label}.html",
            "01_autoresearch_vector/results/REPORT.md",
            f"01_autoresearch_vector/results/{evaluator.final_result_path(round_label).name}",
            "01_autoresearch_vector/results/data_quality.json",
        ],
        "Finalize autoresearch vector evidence",
    )
    push_branch()
    return {"best": best, "rows": rows, "final": final_machine, "final_commit": final_commit, "completed": completed}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--iterations", type=int, default=15)
    parser.add_argument("--refresh", action="store_true")
    parser.add_argument("--llm-provider", choices=("gemini", "openai", "anthropic", "ollama", "none"), default="none")
    parser.add_argument("--finalize", action="store_true", help="consume this round's single locked-holdout evaluation")
    args = parser.parse_args()
    result = autonomous_loop(
        iterations=args.iterations,
        refresh=args.refresh,
        llm_provider=args.llm_provider,
        finalize_round=args.finalize,
    )
    best_experiment = result["best"]["experiment_id"] if result.get("best") else None
    print(json.dumps({"completed": result["completed"], "final_commit": result["final_commit"], "best_experiment": best_experiment}, indent=2))


if __name__ == "__main__":
    mp.freeze_support()
    main()
