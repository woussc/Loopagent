"""Autonomous orchestration entrypoint for the hostile auditor loop.

Fetches remote session branches, materializes the latest upstream artifacts via
`gatekeeper_cli`, and emits exactly one structured JSON verdict on stdout for an
orchestrator.  The exit code remains fail-closed unless `--audit-only` is
forwarded to the gatekeeper.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import sys

MODULE_DIR = Path(__file__).resolve().parent
REPO_ROOT = MODULE_DIR.parent


def fetch_remote_refs(root: Path) -> dict:
    proc = subprocess.run(
        ["git", "fetch", "--all", "--prune"],
        cwd=root,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        timeout=120,
    )
    return {
        "attempted": True,
        "ok": proc.returncode == 0,
        "stderr_tail": proc.stderr[-1000:],
    }


def extract_json_payload(stdout: str) -> tuple[dict | None, str | None]:
    text = stdout.strip()
    if not text:
        return None, "empty stdout"
    try:
        payload = json.loads(text)
        return payload, None
    except json.JSONDecodeError:
        pass
    # If a warning or library message reached stdout before the final verdict,
    # recover the final complete JSON object rather than emitting unstructured text.
    start = text.rfind("\n{")
    if start >= 0:
        candidate = text[start + 1 :]
        try:
            return json.loads(candidate), None
        except json.JSONDecodeError as exc:
            return None, str(exc)
    return None, "no JSON object found"


def build_gatekeeper_command(audit_root: Path, gatekeeper_args: list[str]) -> list[str]:
    return [sys.executable, str(MODULE_DIR / "gatekeeper_cli.py"), "--root", str(audit_root), *gatekeeper_args]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Fetch upstream branches and run the autonomous auditor loop")
    parser.add_argument("--no-fetch", action="store_true", help="skip git fetch --all --prune")
    parser.add_argument("--root", default=str(REPO_ROOT), help="repository checkout to fetch and audit")
    args, gatekeeper_args = parser.parse_known_args(argv)
    audit_root = Path(args.root).resolve()

    fetch_status = {"attempted": False, "ok": False, "stderr_tail": "disabled"}
    if not args.no_fetch:
        try:
            fetch_status = fetch_remote_refs(audit_root)
        except Exception as exc:
            fetch_status = {"attempted": True, "ok": False, "stderr_tail": f"{type(exc).__name__}: {exc}"}

    cmd = build_gatekeeper_command(audit_root, gatekeeper_args)
    try:
        proc = subprocess.run(
            cmd,
            cwd=audit_root,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=1800,
        )
    except Exception as exc:
        payload = {
            "schema_version": 1,
            "status": "error",
            "error": f"loop_runner failed to start gatekeeper: {type(exc).__name__}: {exc}",
            "fetch": fetch_status,
        }
        print(json.dumps(payload, indent=2, sort_keys=True))
        return 2

    payload, parse_error = extract_json_payload(proc.stdout)
    if payload is None:
        payload = {
            "schema_version": 1,
            "status": "error",
            "error": f"gatekeeper did not emit parseable JSON: {parse_error}",
            "returncode": proc.returncode,
            "stdout_tail": proc.stdout[-2000:],
            "stderr_tail": proc.stderr[-2000:],
            "fetch": fetch_status,
        }
        print(json.dumps(payload, indent=2, sort_keys=True))
        return 2

    payload["fetch"] = fetch_status
    if proc.stderr.strip():
        payload["stderr_tail"] = proc.stderr[-2000:]
    print(json.dumps(payload, indent=2, sort_keys=True))
    return proc.returncode


if __name__ == "__main__":
    raise SystemExit(main())
