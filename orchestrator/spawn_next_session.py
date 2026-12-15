from __future__ import annotations

import argparse
import json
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


def read_text(path: Path, max_chars: int = 4_000) -> str:
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8")[:max_chars]


def load_metrics(root: Path = ROOT) -> dict[str, float]:
    report_path = root / "04_nautilus_exec/execution_stress_report.json"
    if not report_path.exists():
        return {"sharpe": 0.0, "pbo": 1.0}
    report = json.loads(report_path.read_text(encoding="utf-8"))
    summary = report.get("summary", {})
    return {
        "sharpe": float(summary.get("best_sharpe", 0.0) or 0.0),
        "pbo": float(summary.get("pbo", 1.0) if summary.get("pbo") is not None else 1.0),
    }


def build_prompt(root: Path, status: dict[str, Any]) -> str:
    state = read_text(root / "STATE.md")
    hypotheses = read_text(root / "NEXT_HYPOTHESES.md")
    return f"""Repo: @{{woussc/Loopagent}}

Continue the Loopagent self-improving research loop in a clean context.

Current verifier metrics: Sharpe={status['sharpe']:.4f} target={status['sharpe_target']:.4f}; PBO={status['pbo']:.4f} max={status['pbo_max']:.4f}; targets_met={status['targets_met']}.

First inspect STATE.md, NEXT_HYPOTHESES.md, EXPERIMENTS.jsonl, and 04_nautilus_exec/execution_stress_report.json. Keep PAPER_ONLY=true, preserve no-leakage tests, run pytest, and commit a focused PR with the next highest-value experiment.

STATE.md excerpt:
{state}

NEXT_HYPOTHESES.md excerpt:
{hypotheses}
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
    prompt = build_prompt(args.root, status)
    org_id = os.environ.get("DEVIN_ORG_ID", "")
    api_key = os.environ.get("DEVIN_API_KEY", "")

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
