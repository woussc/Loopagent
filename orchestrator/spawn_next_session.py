from __future__ import annotations

import argparse
import json
import math
import os
import sys
import urllib.request
from copy import deepcopy
from importlib import import_module
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

audit_mod = import_module("03_auditor_skfolio.audit")

API_BASE = "https://api.devin.ai"
DEFAULT_CONFIG = ROOT / "orchestrator/devin_automation_config.json"
MAX_TRIALS_WITHOUT_PASS = 500
DSR_MIN = 0.95
PBO_GATE_MAX = 0.30
TWO_TICK_CASE = "2_tick_delayed_2x_fee"
AUTONOMY_INSTRUCTION = (
    "Never pause to ask for permission on bug fixes, review comments, or hypothesis selection; "
    "resolve deterministically, push, and exit cleanly when CI is green."
)


def read_text(path: Path, max_chars: int = 4_000) -> str:
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8")[:max_chars]


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    rows: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def count_trials(root: Path = ROOT) -> int:
    rows = read_jsonl(root / "EXPERIMENTS.jsonl")
    experiment_rows = sum(1 for row in rows if isinstance(row.get("metrics"), dict))
    explicit_counts = []
    for row in rows:
        try:
            explicit_counts.append(int(row.get("n_trials", 0) or 0))
        except (TypeError, ValueError):
            continue
    return max([experiment_rows, *explicit_counts], default=0)


def load_report(root: Path = ROOT) -> dict[str, Any]:
    report_path = root / "04_nautilus_exec/execution_stress_report.json"
    if not report_path.exists():
        return {}
    return json.loads(report_path.read_text(encoding="utf-8"))


def two_tick_stress_pass(report: dict[str, Any]) -> bool:
    best = report.get("stress_cases", {}).get(TWO_TICK_CASE, {}).get("best", {})
    try:
        sharpe = float(best.get("event_sharpe", 0.0) or 0.0)
        fills = int(best.get("fills", 0) or 0)
    except (TypeError, ValueError):
        return False
    return math.isfinite(sharpe) and sharpe > 0.0 and fills > 0


def load_metrics(root: Path = ROOT) -> dict[str, float | bool]:
    report = load_report(root)
    summary = report.get("summary", {})
    two_tick_best = report.get("stress_cases", {}).get(TWO_TICK_CASE, {}).get("best", {})
    return {
        "sharpe": float(summary.get("best_sharpe", 0.0) or 0.0),
        "pbo": float(summary.get("pbo", 1.0) if summary.get("pbo") is not None else 1.0),
        "dsr": float(summary.get("dsr", two_tick_best.get("dsr", 0.0)) or 0.0),
        "two_tick_stress_pass": two_tick_stress_pass(report),
    }


def evaluate_hard_stop(root: Path, metrics: dict[str, Any]) -> dict[str, Any]:
    n_trials = count_trials(root)
    dsr = float(metrics.get("dsr", 0.0) or 0.0)
    pbo = float(metrics.get("pbo", 1.0) if metrics.get("pbo") is not None else 1.0)
    stress_pass = bool(metrics.get("two_tick_stress_pass", False))
    all_gates_passed = dsr >= DSR_MIN and pbo <= PBO_GATE_MAX and stress_pass
    max_trials_exceeded = n_trials > MAX_TRIALS_WITHOUT_PASS and not all_gates_passed
    stop_reason = None
    if all_gates_passed:
        stop_reason = "all_gates_passed"
    elif max_trials_exceeded:
        stop_reason = "max_trials_exceeded"
    return {
        "n_trials": n_trials,
        "max_trials_without_pass": MAX_TRIALS_WITHOUT_PASS,
        "dsr": dsr,
        "dsr_min": DSR_MIN,
        "pbo_gate_max": PBO_GATE_MAX,
        "two_tick_stress_pass": stress_pass,
        "all_gates_passed": all_gates_passed,
        "max_trials_exceeded": max_trials_exceeded,
        "stop_spawning": stop_reason is not None,
        "stop_reason": stop_reason,
    }


def build_prompt(root: Path, status: dict[str, Any]) -> str:
    autonomy_policy = read_text(root / "AUTONOMY_POLICY.md", max_chars=8_000)
    program = read_text(root / "program.md", max_chars=8_000)
    state = read_text(root / "STATE.md")
    hypotheses = read_text(root / "NEXT_HYPOTHESES.md")
    return f"""AUTONOMY_POLICY.md:
{autonomy_policy}

program.md:
{program}

STATE.md:
{state}

NEXT_HYPOTHESES.md:
{hypotheses}

Repo: @{{woussc/Loopagent}}

Continue the Loopagent self-improving research loop in a clean context.

{AUTONOMY_INSTRUCTION}

Current verifier metrics: Sharpe={status['sharpe']:.4f} target={status['sharpe_target']:.4f}; PBO={status['pbo']:.4f} max={status['pbo_max']:.4f}; DSR={status['dsr']:.4f} min={status['dsr_min']:.4f}; 2-tick stress pass={status['two_tick_stress_pass']}; n_trials={status['n_trials']}/{status['max_trials_without_pass']}; targets_met={status['targets_met']}; stop_spawning={status['stop_spawning']}.

First inspect the prepended policy/program/state/hypothesis context plus EXPERIMENTS.jsonl and 04_nautilus_exec/execution_stress_report.json. Keep PAPER_ONLY=true, preserve no-leakage tests, run pytest, and commit a focused PR with the next highest-value experiment.
"""


def post_json(url: str, payload: dict[str, Any], api_key: str) -> dict[str, Any]:
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode(),
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as response:
        body = response.read().decode()
        return json.loads(body) if body else {}


def load_automation_config(path: Path = DEFAULT_CONFIG) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def automation_payload(config: dict[str, Any], prompt: str) -> dict[str, Any]:
    payload = deepcopy(config["automation"])
    payload["actions"][0]["prompt"] = prompt
    return payload


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Dry-run or trigger the next Loopagent Devin session.")
    parser.add_argument("--execute", action="store_true", help="Actually call the Devin v3 API; default is dry-run.")
    parser.add_argument("--create-automation", action="store_true", help="Create the recurring automation instead of a one-off session.")
    parser.add_argument("--spawn-if-met", action="store_true", help="Spawn even when Sharpe/PBO targets are already met.")
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    args = parser.parse_args(argv)

    metrics = load_metrics(args.root)
    status = audit_mod.target_status(metrics)
    status.update(evaluate_hard_stop(args.root, metrics))
    prompt = build_prompt(args.root, status)
    org_id = os.environ.get("DEVIN_ORG_ID", "")
    api_key = os.environ.get("DEVIN_API_KEY", "")

    if args.execute and status["stop_spawning"]:
        print(json.dumps({"action": "skipped", "reason": status["stop_reason"], "status": status}, sort_keys=True))
        return 0

    if args.execute and status["targets_met"] and not args.spawn_if_met:
        print(json.dumps({"action": "skipped", "reason": "targets_met", "status": status}, sort_keys=True))
        return 0

    if args.create_automation:
        payload = automation_payload(load_automation_config(args.config), prompt)
        endpoint = f"{API_BASE}/v3/organizations/{org_id}/automations"
    else:
        payload = {
            "prompt": prompt,
            "title": "Loopagent next research iteration",
            "tags": ["loopagent", "self-trigger"],
        }
        endpoint = f"{API_BASE}/v3/organizations/{org_id}/sessions"

    if not args.execute:
        print(json.dumps({"action": "dry_run", "endpoint": endpoint, "status": status, "would_skip_without_spawn_if_met": bool(status["targets_met"] and not args.spawn_if_met), "payload": payload}, indent=2, sort_keys=True))
        return 0
    if not api_key or not org_id:
        print("DEVIN_API_KEY and DEVIN_ORG_ID are required with --execute", file=sys.stderr)
        return 2

    response = post_json(endpoint, payload, api_key)
    print(json.dumps({"action": "executed", "endpoint": endpoint, "response": response}, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
