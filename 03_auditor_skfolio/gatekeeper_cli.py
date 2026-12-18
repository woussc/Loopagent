"""Automated hostile statistical auditor gatekeeper.

Runs three independent audit tracks in a worker pool:

A. future-mutation leakage red-team (`pytest` suite)
B. multiple-testing overfit gate (DSR/PBO/retention/random-entry null)
C. portfolio and tail-risk optimization loop (four skfolio allocators)

The CLI writes machine-readable approvals and structured feedback for future
Session 1/2 loops.  It is intentionally independent of upstream research code.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import traceback

import numpy as np
import pandas as pd

MODULE_DIR = Path(__file__).resolve().parent
REPO_ROOT = MODULE_DIR.parent
sys.path.insert(0, str(MODULE_DIR))
sys.path.insert(0, str(REPO_ROOT))

from allocator import AllocationAudit, allocator_universe, audit_allocator_pool
from data_adapter import (
    append_experiment,
    discover_artifacts,
    download_public_etf_ohlcv,
    experiment_file_candidates,
    latest_session1_signal,
    load_signal_parquet,
    materialize_branch_artifacts,
    max_experiment_count,
    read_experiment_count,
    returns_from_panel,
)
from overfit_metrics import OverfitDecision, evaluate_overfit_gate, momentum_strategy_returns
from qlib_audit import evaluate_upstream_qlib
from vector_audit import evaluate_live_vector_candidate
from upstream_audit import evaluate_upstream_session1

RESULTS_DIR = MODULE_DIR / "results"


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def json_safe(value):
    if isinstance(value, dict):
        return {str(k): json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe(v) for v in value]
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return float(value)
    if isinstance(value, (np.bool_,)):
        return bool(value)
    if isinstance(value, (pd.Timestamp,)):
        return value.isoformat()
    return value


def run_track_a_leakage(root: Path) -> dict:
    cmd = [sys.executable, "-m", "pytest", str(MODULE_DIR / "tests"), "-q"]
    env = os.environ.copy()
    env["PYTHONHASHSEED"] = "0"
    proc = subprocess.run(
        cmd,
        cwd=root,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        timeout=180,
    )
    return {
        "passed": proc.returncode == 0,
        "returncode": proc.returncode,
        "output_tail": proc.stdout[-4000:],
        "command": " ".join(cmd),
    }


def invalid_overfit_decision(n_trials: int, error: str) -> OverfitDecision:
    return OverfitDecision(
        dsr=0.0,
        pbo=1.0,
        is_sharpe=0.0,
        oos_sharpe=0.0,
        retention_ratio=0.0,
        random_null_sharpe_p95=0.0,
        random_null_sharpe_mean=0.0,
        random_null_percentile=0.0,
        n_trials=n_trials,
        passed=False,
        reasons=["track B internal error: " + error[-300:]],
        valid=False,
    )


def load_harness(root: Path, start: str, end: str | None, offline: bool = False) -> tuple[pd.DataFrame, dict]:
    cache_dir = MODULE_DIR / "data"
    panel, provenance = download_public_etf_ohlcv(
        start=start,
        end=end,
        cache_dir=cache_dir,
        allow_network=not offline,
    )
    returns = returns_from_panel(panel)
    discovery = discover_artifacts(root)
    metadata: dict[str, object] = {
        "price_provenance": provenance,
        "artifact_discovery": discovery.as_dict(),
        "signal_adapters": [],
    }
    for label, path in [
        ("signals_v1", discovery.signals_v1),
        ("signals_v2", discovery.signals_v2),
        ("ml_signals_v2", discovery.ml_signals_v2),
    ]:
        if path is None:
            continue
        try:
            signals, signal_meta = load_signal_parquet(path)
            metadata["signal_adapters"].append({"label": label, "status": "loaded", **signal_meta})
        except Exception as exc:
            metadata["signal_adapters"].append(
                {"label": label, "status": "adapter_error", "path": str(path), "error": str(exc)}
            )
    return returns, metadata


def strategy_gate_approved(audit, overfit, leakage: dict, track_errors: dict) -> bool:
    return bool(audit.passed and overfit.passed and leakage.get("passed", False) and not track_errors)


def signal_adapter_errors(metadata: dict) -> dict[str, str]:
    return {
        str(item.get("label", "unknown")): str(item.get("error", "adapter failed"))
        for item in metadata.get("signal_adapters", [])
        if item.get("status") != "loaded"
    }


def run_track_b_overfit(
    returns: pd.DataFrame,
    n_trials: int,
    random_runs: int,
    upstream: dict | None = None,
    signal_source: str = "auto",
) -> tuple[object, dict, dict]:
    if signal_source == "qlib":
        audit_root = upstream["root"] if upstream and upstream.get("root") else REPO_ROOT
        return evaluate_upstream_qlib(
            root=audit_root,
            n_trials=n_trials,
            random_runs=random_runs,
        )
    if signal_source == "vector_live":
        audit_root = upstream["root"] if upstream and upstream.get("root") else REPO_ROOT
        return evaluate_live_vector_candidate(
            root=audit_root,
            n_trials=n_trials,
            random_runs=random_runs,
            offline=not (upstream.get("allow_network", True) if upstream else True),
        )
    if signal_source in ("auto", "vector") and upstream and upstream.get("signals_path") and upstream.get("experiments_path"):
        result = evaluate_upstream_session1(
            root=upstream["root"],
            signals_path=upstream["signals_path"],
            experiments_path=upstream["experiments_path"],
            cache_dir=upstream["cache_dir"],
            n_trials=n_trials,
            random_runs=random_runs,
            allow_network=upstream.get("allow_network", True),
        )
        return result.decision, result.artifacts, result.metadata
    if signal_source == "auto" and upstream and upstream.get("root"):
        qlib_val = Path(upstream["root"]) / "02_qlib_rd_loop/results/validation_qlib_backtest_report.csv"
        qlib_ho = Path(upstream["root"]) / "02_qlib_rd_loop/results/holdout_qlib_backtest_report.csv"
        if qlib_val.exists() and qlib_ho.exists():
            return evaluate_upstream_qlib(
                root=upstream["root"],
                n_trials=n_trials,
                random_runs=random_runs,
            )
    candidate = momentum_strategy_returns(returns, lookback=63)
    decision, artifacts = evaluate_overfit_gate(returns, candidate, n_trials=n_trials, random_runs=random_runs)
    return decision, artifacts, {"mode": "standalone_public_etf_harness"}


def run_track_c_allocators(returns: pd.DataFrame, quick: bool) -> tuple[dict, dict, dict]:
    return audit_allocator_pool(returns, quick=quick, max_workers=4)


def classify_rejections(overfit, allocator_audits: dict[str, AllocationAudit], leakage: dict) -> list[dict]:
    entries: list[dict] = []
    timestamp = utc_now()
    if not leakage.get("passed", False):
        entries.append(
            {
                "timestamp": timestamp,
                "strategy": "upstream_signal_pipeline",
                "track": "A_leakage_red_team",
                "root_cause": "future-mutation leakage invariant failed",
                "evidence": leakage.get("output_tail", "")[-500:],
                "next_hypothesis": "Rebuild feature generation using only expanding/trailing windows; shift execution weights by one bar and rerun mutation tests before any optimization.",
            }
        )
    for reason in overfit.reasons:
        if "PBO" in reason:
            hypothesis = "Reduce hypothesis fragmentation and regime concentration; require stable factor exposure across CPCV recombined paths before increasing trial count."
            root = "multiple-testing/overfit failure across CPCV paths"
        elif "retention" in reason:
            hypothesis = "Shorten signal half-life or add regime-conditional exposure caps; the in-sample edge does not survive walk-forward deployment."
            root = "in-sample to out-of-sample Sharpe decay"
        else:
            hypothesis = "Lower effective N_trials by pre-registering parameter grids and reuse frozen validation splits; marginal Sharpe is indistinguishable from repeated-search noise."
            root = "insufficient DSR after cumulative trial adjustment"
        entries.append(
            {
                "timestamp": timestamp,
                "strategy": "upstream_session1_signals" if "locked-holdout" in reason else ("standalone_momentum_harness" if not entries else "audited_strategy"),
                "track": "B_multiple_testing_gate",
                "root_cause": root,
                "evidence": reason,
                "next_hypothesis": hypothesis,
            }
        )
    for name, audit in allocator_audits.items():
        for diagnostic in audit.diagnostics:
            if "turnover" in diagnostic:
                hypothesis = "Add turnover penalties and minimum holding periods in Session 2; test whether gross alpha survives 5-10 bps round-trip costs."
                root = "turnover too high for net edge"
            elif "factor-shock" in diagnostic or "synthetic" in diagnostic:
                hypothesis = "Increase tail diversification and test CVaR-aware constraints under vine-copula stressed dependence, not only historical covariance."
                root = "tail fragility under synthetic stress"
            elif "crisis" in diagnostic:
                hypothesis = "Separate crisis-regime validation and avoid selecting parameters whose returns are concentrated in one macro regime."
                root = "regime concentration in crisis windows"
            elif "non-positive" in diagnostic:
                hypothesis = "Reject the raw signal before allocation; no allocator can create positive net expectancy from negative-edge inputs."
                root = "negative net expectancy"
            else:
                hypothesis = "Inspect allocator constraints and CPCV instability before promoting this configuration."
                root = diagnostic
            entries.append(
                {
                    "timestamp": timestamp,
                    "strategy": name,
                    "track": "C_portfolio_tail_risk_loop",
                    "root_cause": root,
                    "evidence": diagnostic,
                    "next_hypothesis": hypothesis,
                }
            )
    return entries


def build_zero_approval_remediation_directives(overfit, leakage: dict) -> list[dict]:
    """Build the exact three machine-readable directives required on rejection.

    The directives use Session 1's existing parameter names where possible, while
    remaining explicit enough for Session 2's ML loop to implement equivalent
    constraints.  They are deterministic aside from the evidence metrics so
    downstream agents can consume them without interpreting prose.
    """
    evidence = {
        "dsr": round(float(overfit.dsr), 6),
        "pbo": round(float(overfit.pbo), 6),
        "selection_sharpe": round(float(overfit.is_sharpe), 6),
        "locked_holdout_sharpe": round(float(overfit.oos_sharpe), 6),
        "retention_ratio": round(float(overfit.retention_ratio), 6),
        "n_trials": int(overfit.n_trials),
        "leakage_passed": bool(leakage.get("passed", False)),
    }
    common_targets = ["session-1-autoresearch-vector", "session-2-qlib-rd-loop"]
    return [
        {
            "schema_version": 1,
            "directive_id": "remediation_reduce_turnover",
            "target_sessions": common_targets,
            "action": "reduce_turnover",
            "priority": 1,
            "parameter_patch": {
                "smooth_span": 10,
                "min_holding_days": 5,
                "max_weight_change_per_day": 0.10,
                "turnover_penalty_bps": 10,
            },
            "rationale": "The selection-window edge does not survive cost-adjusted locked-holdout deployment; reduce trading intensity before adding alpha complexity.",
            "evidence": evidence,
            "success_criteria": {
                "locked_holdout_retention_min": 0.50,
                "cost_adjusted_locked_holdout_sharpe_min": 0.0,
                "annual_turnover_max": 12.0,
            },
        },
        {
            "schema_version": 1,
            "directive_id": "remediation_add_regime_filter",
            "target_sessions": common_targets,
            "action": "add_regime_filter",
            "priority": 2,
            "parameter_patch": {
                "regime_strength": 0.85,
                "regime_vol_cap": 0.30,
                "regime_window": 100,
                "risk_off_max_gross": 0.50,
            },
            "rationale": "The failure is concentrated in walk-forward deployment, so exposure must contract in high-volatility or downtrend regimes instead of relying on static beta.",
            "evidence": evidence,
            "success_criteria": {
                "crisis_2022_sharpe_min": -1.0,
                "locked_holdout_retention_min": 0.50,
                "max_drawdown_max": 0.15,
            },
        },
        {
            "schema_version": 1,
            "directive_id": "remediation_cut_feature_count",
            "target_sessions": common_targets,
            "action": "cut_feature_count",
            "priority": 3,
            "parameter_patch": {
                "active_feature_count_max": 3,
                "freeze_feature_set": ["momentum", "trend", "avwap"],
                "w_reversal": 0.0,
                "w_carry": 0.0,
                "pre_register_parameter_grid": True,
            },
            "rationale": "Exact cumulative trial count is high relative to the evidence; shrinking and pre-registering the feature/search space reduces multiple-testing noise before the next holdout run.",
            "evidence": evidence,
            "success_criteria": {
                "n_trials_increment_max": 5,
                "dsr_min": 0.95,
                "pbo_max": 0.30,
                "locked_holdout_retention_min": 0.50,
            },
        },
    ]


def append_next_hypotheses(entries: list[dict], path: Path, directives: list[dict] | None = None) -> None:
    if not entries and not directives:
        return
    existing = path.read_text(encoding="utf-8") if path.exists() else "# Next Hypotheses\n"
    lines = [existing.rstrip(), "", f"## Auditor feedback — {utc_now()}", ""]
    for entry in entries:
        compact = {key: " ".join(str(value).split()) for key, value in entry.items()}
        if len(compact["evidence"]) > 700:
            compact["evidence"] = "..." + compact["evidence"][-700:]
        lines.append(
            "- **{strategy}** (`{track}`): {root_cause}. Evidence: `{evidence}`. Next: {next_hypothesis}".format(
                **compact
            )
        )
    if directives:
        lines.extend(
            [
                "",
                "### Machine-readable remediation directives",
                "",
                "```json",
                json.dumps(json_safe(directives), indent=2, sort_keys=True),
                "```",
            ]
        )
    lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def update_state(
    path: Path,
    overfit,
    allocator_audits: dict[str, AllocationAudit],
    leakage: dict,
    metadata: dict,
) -> None:
    approved = [name for name, audit in allocator_audits.items() if audit.passed and overfit.passed and leakage.get("passed")]
    clean = [name for name, audit in allocator_audits.items() if audit.passed and not audit.diagnostics]
    flagged = [name for name, audit in allocator_audits.items() if name not in clean]
    original = path.read_text(encoding="utf-8") if path.exists() else "# Loopagent State\n"
    marker = "## Latest auditor diagnosis"
    head = original.split(marker)[0].rstrip() if marker in original else original.rstrip()
    overfit_status = (
        f"`{'PASS' if overfit.passed else 'FAIL'}`; DSR `{overfit.dsr:.3f}`, PBO `{overfit.pbo:.3f}`, retention `{overfit.retention_ratio:.1%}`, N_trials `{overfit.n_trials}`"
        if overfit.valid
        else "`ERROR`; no valid strategy backtest metrics"
    )
    lines = [
        head,
        "",
        marker,
        "",
        f"- Last run: `{utc_now()}`",
        f"- Track A leakage red-team: `{'PASS' if leakage.get('passed') else 'FAIL'}`",
        f"- Track B overfit gate: {overfit_status}",
        f"- Track C allocator loop: globally approved `{', '.join(approved) if approved else 'none'}`; clean allocator diagnostics `{', '.join(clean) if clean else 'none'}`; flagged `{', '.join(flagged) if flagged else 'none'}`",
        f"- Data provenance: `{metadata.get('overfit_track', {}).get('market_data_provenance', metadata.get('price_provenance', 'unknown'))}`",
        "",
        "### Root-cause feedback for future loops",
    ]
    if not overfit.valid:
        lines.append("- Overfit gate infrastructure/data error: no valid strategy evidence; fix the auditor input before issuing strategy remediation.")
    elif overfit.reasons:
        for reason in overfit.reasons:
            lines.append(f"- Overfit gate rejection: {reason}")
    else:
        lines.append("- Overfit gate passed; retain frozen CPCV validation protocol.")
    for name, audit in allocator_audits.items():
        if audit.diagnostics:
            lines.append(f"- `{name}`: " + "; ".join(audit.diagnostics))
        else:
            lines.append(f"- `{name}`: passed allocator stress/tail diagnostics")
    lines.extend(
        [
            "",
            "## Operational instructions for future loops",
            "",
            "- Do not increase signal complexity when any overfit gate fails; first reduce effective trial count and freeze validation splits.",
            "- Treat future-mutation leakage tests as a hard stop: no optimization or allocator experiment counts as evidence while they fail.",
            "- Reuse this auditor's exact CPCV purging/embargo settings before changing Session 1 or Session 2 hypotheses.",
            "",
        ]
    )
    path.write_text("\n".join(lines), encoding="utf-8")


def write_report(
    path: Path,
    metadata: dict,
    leakage: dict,
    overfit,
    overfit_artifacts: dict[str, pd.DataFrame],
    allocator_audits: dict[str, AllocationAudit],
    approved: list[dict],
) -> None:
    lines = [
        "# Hostile Statistical Auditor Report",
        "",
        f"Generated: `{utc_now()}`",
        "",
        "## Executive verdict",
        "",
        f"- Leakage red-team: **{'PASS' if leakage.get('passed') else 'FAIL'}**",
        f"- Multiple-testing gate: **{'PASS' if overfit.passed else ('FAIL' if overfit.valid else 'ERROR')}**",
        f"- Approved strategies: **{len(approved)}**",
        "",
        "## Artifact discovery",
        "",
        "```json",
        json.dumps(json_safe(metadata), indent=2),
        "```",
        "",
        "## Track B — overfit gate",
        "",
    ]
    if overfit.valid:
        lines.extend(
            [
                "| Metric | Value | Threshold | Verdict |",
                "|---|---:|---:|---|",
                f"| Deflated Sharpe Ratio | {overfit.dsr:.4f} | >= 0.950 | {'PASS' if overfit.dsr >= 0.95 else 'FAIL'} |",
                f"| Probability of Backtest Overfitting | {overfit.pbo:.4f} | <= 0.300 | {'PASS' if overfit.pbo <= 0.30 else 'FAIL'} |",
                f"| OOS/IS Sharpe retention | {overfit.retention_ratio:.2%} | >= 50% | {'PASS' if overfit.retention_ratio >= 0.5 else 'FAIL'} |",
                f"| Random-entry null percentile | {overfit.random_null_percentile:.2%} | diagnostic | INFO |",
                f"| Random-entry null p95 Sharpe | {overfit.random_null_sharpe_p95:.3f} | diagnostic | INFO |",
            ]
        )
    else:
        lines.append("No valid strategy backtest metrics: track B failed before evaluation, so placeholder scores are suppressed.")
    lines.extend(["", "### PBO split details", ""])
    details = overfit_artifacts.get("pbo_details", pd.DataFrame())
    if not details.empty:
        lines.append(details.reset_index().to_markdown(index=False))
    else:
        lines.append("No CPCV split details available.")
    lines.extend(["", "## Track C — allocator and tail-risk loop", ""])
    rows = []
    for audit in allocator_audits.values():
        row = audit.as_dict()
        row.pop("cpcv_path_sharpes", None)
        row["diagnostics"] = "; ".join(audit.diagnostics) or "none"
        rows.append(row)
    if rows:
        compact = pd.DataFrame(rows)
        cols = [
            "allocator",
            "passed",
            "sharpe",
            "annualized_volatility",
            "max_drawdown",
            "cvar_95",
            "crisis_2020_sharpe",
            "crisis_2022_sharpe",
            "synthetic_factor_shock_cvar_95",
            "turnover_annualized",
            "net_sharpe_after_cost",
            "diagnostics",
        ]
        lines.append(compact[cols].to_markdown(index=False))
    lines.extend(
        [
            "",
            "## skfolio primitives exercised",
            "",
            "- `CombinatorialPurgedCV` with purging and embargoing for CPCV/PBO and allocator recombined-path diagnostics",
            "- `WalkForward` for causal IS/OOS retention measurement",
            "- `InverseVolatility`, `HierarchicalRiskParity`, `NestedClustersOptimization`, and `DistributionallyRobustCVaR` allocation loops",
            "- `MeanRisk` with `RiskMeasure.CVAR` as the NCO inner estimator",
            "- `SyntheticData` vine-copula sampling plus deterministic common-factor shock stress tests",
            "",
            "## Rejection feedback policy",
            "",
            "Every rejection is appended to `NEXT_HYPOTHESES.md` and summarized in `STATE.md`. Future loops must address the exact root cause before adding complexity or increasing trial count.",
            "",
        ]
    )
    path.write_text("\n".join(lines), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run hostile auditor gatekeeper")
    parser.add_argument("--root", default=str(REPO_ROOT), help="repository root")
    parser.add_argument("--start", default="2018-01-01", help="public ETF harness start date")
    parser.add_argument("--end", default=None, help="public ETF harness end date")
    parser.add_argument("--quick", action="store_true", help="use shorter allocator windows")
    parser.add_argument("--offline", action="store_true", help="disable ETF download and use deterministic fallback")
    parser.add_argument("--random-runs", type=int, default=500, help="random-entry null runs")
    parser.add_argument("--skip-pytest", action="store_true", help="skip external pytest invocation")
    parser.add_argument(
        "--signal-source",
        choices=("auto", "vector", "qlib", "vector_live"),
        default="auto",
        help="upstream signal source for Track B overfit audit (auto, vector, or qlib)",
    )
    parser.add_argument(
        "--audit-only",
        action="store_true",
        help="always exit zero after writing evidence; default is fail-closed when hard gates reject",
    )
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    started = utc_now()
    cache_dir = MODULE_DIR / "data"
    materialized = materialize_branch_artifacts(
        root,
        cache_dir / "upstream",
        names=("signals_v1.parquet", "signals_v2.parquet", "ml_signals_v2.parquet", "EXPERIMENTS.jsonl", "strategy_candidate.py"),
    )
    returns, metadata = load_harness(root, args.start, args.end, offline=args.offline)
    ingestion_errors = signal_adapter_errors(metadata)
    discovery = discover_artifacts(root)
    experiment_candidates = experiment_file_candidates(root)
    n_trials, selected_experiments_path = max_experiment_count(experiment_candidates)
    root_experiments_path = root / "EXPERIMENTS.jsonl"
    metadata["n_trials_exact"] = n_trials
    metadata["experiments_candidates"] = [str(p) for p in experiment_candidates]
    metadata["selected_experiments_path"] = str(selected_experiments_path) if selected_experiments_path else None
    metadata["materialized_branch_artifacts"] = [str(p) for p in materialized]
    metadata["harness_rows"] = len(returns)
    metadata["harness_assets"] = list(map(str, returns.columns))
    upstream: dict[str, object] | None = None
    session1_signal = latest_session1_signal(discovery)
    if args.signal_source in ("qlib", "vector_live"):
        upstream = {"root": root, "allow_network": not args.offline}
    elif session1_signal and selected_experiments_path and n_trials > 0:
        upstream = {
            "root": root,
            "signals_path": session1_signal,
            "experiments_path": selected_experiments_path,
            "cache_dir": cache_dir / "upstream",
            "allow_network": not args.offline,
        }
    elif args.signal_source == "auto":
        upstream = {"root": root}
    metadata["signal_source"] = args.signal_source
    metadata["upstream_audit_enabled"] = upstream is not None and (
        args.signal_source in ("qlib", "vector_live") or bool(upstream.get("signals_path"))
    )
    metadata["selected_session1_signal"] = str(session1_signal) if session1_signal else None

    # Tracks A/B/C run independently in a worker pool.  Each returns structured
    # evidence; failures in one track do not suppress evidence from the others.
    leakage: dict
    overfit = None
    overfit_artifacts: dict[str, pd.DataFrame] = {}
    overfit_metadata: dict = {}
    allocator_audits: dict[str, AllocationAudit] = {}
    allocator_pnl: dict[str, pd.Series] = {}
    allocator_paths: dict[str, pd.DataFrame] = {}
    track_errors: dict[str, str] = {}
    if ingestion_errors:
        track_errors["artifact_ingestion"] = json.dumps(json_safe(ingestion_errors), sort_keys=True)
    if str(metadata.get("price_provenance", "")).endswith("-partial"):
        track_errors["harness_market_data"] = (
            "incomplete public ETF market data; allocator approval is blocked instead of scoring a reduced universe"
        )

    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = {}
        if args.skip_pytest:
            leakage = {"passed": True, "returncode": 0, "output_tail": "pytest skipped by CLI flag", "command": "skipped"}
        else:
            futures[pool.submit(run_track_a_leakage, root)] = "A_leakage"
        futures[pool.submit(run_track_b_overfit, returns, n_trials, args.random_runs, upstream, args.signal_source)] = "B_overfit"
        futures[pool.submit(run_track_c_allocators, returns, args.quick)] = "C_allocators"
        for future in as_completed(futures):
            track = futures[future]
            try:
                result = future.result()
                if track == "A_leakage":
                    leakage = result
                elif track == "B_overfit":
                    overfit, overfit_artifacts, overfit_metadata = result
                else:
                    allocator_audits, allocator_pnl, allocator_paths = result
            except Exception:
                track_errors[track] = traceback.format_exc()

    if "A_leakage" not in futures.values() and args.skip_pytest:
        pass
    elif "leakage" not in locals():
        leakage = {"passed": False, "returncode": 99, "output_tail": track_errors.get("A_leakage", "track missing"), "command": "failed"}
    if overfit is None:
        # Preserve fail-closed behavior if metrics construction itself fails.
        overfit = invalid_overfit_decision(n_trials, track_errors.get("B_overfit", "unknown"))
    if not allocator_audits:
        track_errors.setdefault("C_allocators", "no allocator audits completed")
    metadata["overfit_track"] = overfit_metadata

    approved = []
    for name, audit in sorted(allocator_audits.items()):
        if strategy_gate_approved(audit, overfit, leakage, track_errors):
            approved.append(
                {
                    "strategy_id": f"standalone_etf_{name}",
                    "allocator": name,
                    "approved_at": utc_now(),
                    "metrics": audit.as_dict(),
                    "overfit_gate": overfit.as_dict(),
                    "leakage_gate": {"passed": leakage.get("passed", False)},
                }
            )

    rejection_entries = classify_rejections(overfit, allocator_audits, leakage)
    if not overfit.valid:
        rejection_entries = [entry for entry in rejection_entries if entry.get("track") != "B_multiple_testing_gate"]
    remediation_directives = build_zero_approval_remediation_directives(overfit, leakage) if not approved and overfit.valid else []
    append_next_hypotheses(rejection_entries, root / "NEXT_HYPOTHESES.md", directives=remediation_directives)
    update_state(root / "STATE.md", overfit, allocator_audits, leakage, metadata)

    payload = {
        "generated_at": utc_now(),
        "started_at": started,
        "approved_count": len(approved),
        "approved_strategies": approved,
        "allocator_audits": {name: audit.as_dict() for name, audit in sorted(allocator_audits.items())},
        "overfit_gate": overfit.as_dict(),
        "leakage_gate": leakage,
        "track_errors": track_errors,
        "remediation_directives": remediation_directives,
        "metadata": metadata,
    }
    (RESULTS_DIR / "approved_strategies.json").write_text(
        json.dumps(json_safe(payload), indent=2, sort_keys=True), encoding="utf-8"
    )
    for name, frame in overfit_artifacts.items():
        if isinstance(frame, pd.DataFrame) and not frame.empty:
            frame.to_csv(RESULTS_DIR / f"{name}.csv")
    for name, series in allocator_pnl.items():
        series.to_frame("net_return").to_csv(RESULTS_DIR / f"allocator_{name}_returns.csv")

    write_report(
        MODULE_DIR / "REPORT.md",
        metadata,
        leakage,
        overfit,
        overfit_artifacts,
        allocator_audits,
        approved,
    )

    experiment_row = {
        "experiment_id": f"auditor_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}",
        "session": "session-3-auditor-skfolio",
        "timestamp": utc_now(),
        "event": "hostile_audit_completed",
        "n_trials": n_trials,
        "approved_count": len(approved),
        "leakage_passed": bool(leakage.get("passed", False)),
        "rejection_count": len(rejection_entries),
    }
    if overfit.valid:
        experiment_row.update(
            {
                "dsr": overfit.dsr,
                "pbo": overfit.pbo,
                "oos_sharpe": overfit.oos_sharpe,
                "is_sharpe": overfit.is_sharpe,
            }
        )
    else:
        experiment_row["overfit_error"] = track_errors.get("B_overfit", "track B did not produce valid metrics")[-500:]
    append_experiment(root_experiments_path, experiment_row)
    hard_gates_passed = bool(leakage.get("passed", False)) and bool(overfit.passed) and not track_errors
    verdict = {
        "schema_version": 1,
        "generated_at": utc_now(),
        "status": "approved" if hard_gates_passed and approved else ("error" if track_errors else "rejected"),
        "hard_gates_passed": hard_gates_passed,
        "leakage_passed": bool(leakage.get("passed", False)),
        "overfit_passed": bool(overfit.passed),
        "approved_count": len(approved),
        "n_trials": int(n_trials),
        "overfit_gate": overfit.as_dict(),
        "remediation_directives": remediation_directives,
        "ingested_signals": metadata.get("signal_adapters", []),
        "selected_session1_signal": metadata.get("selected_session1_signal"),
        "track_errors": track_errors,
        "artifacts": {
            "approved_strategies": str(RESULTS_DIR / "approved_strategies.json"),
            "loop_verdict": str(RESULTS_DIR / "loop_verdict.json"),
            "report": str(MODULE_DIR / "REPORT.md"),
            "next_hypotheses": str(root / "NEXT_HYPOTHESES.md"),
            "state": str(root / "STATE.md"),
            "experiments": str(root_experiments_path),
        },
    }
    (RESULTS_DIR / "loop_verdict.json").write_text(
        json.dumps(json_safe(verdict), indent=2, sort_keys=True), encoding="utf-8"
    )
    print(json.dumps(json_safe(verdict), indent=2))
    if args.audit_only:
        return 0
    return 0 if hard_gates_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
