from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REQUIRED_KEYS = {"experiment_id", "module", "timestamp_utc", "case", "iteration", "params", "metrics", "no_leakage_checks"}
VECTOR_TRIAL_KEYS = {
    "experiment_id",
    "timestamp",
    "session",
    "branch",
    "hypothesis",
    "N_trials_cumulative",
    "IS_Sharpe",
    "Val_Sharpe",
    "MaxDD",
    "turnover",
    "keep_or_discard",
    "failure_reason",
    "params",
}
VECTOR_MARKERS = {"IS_Sharpe", "Val_Sharpe", "N_trials_cumulative", "keep_or_discard"}


def verify(path: Path) -> dict:
    if not path.exists():
        raise FileNotFoundError(f"missing {path}")
    rows = []
    errors = []
    for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            errors.append(f"line {lineno}: invalid JSON: {exc}")
            continue
        if row.get("module") == "04_nautilus_exec":
            missing = sorted(REQUIRED_KEYS - set(row))
        elif row.get("event") == "round_status":
            missing = sorted({"timestamp", "event", "round", "status"} - set(row))
        elif "event" in row:
            # Qlib/RD and audit events are heterogeneous records and do not use
            # the execution/vector trial schema. They still require a timestamp.
            missing = [] if ("timestamp" in row or "timestamp_utc" in row) else ["timestamp"]
        elif VECTOR_MARKERS & set(row):
            missing = sorted(VECTOR_TRIAL_KEYS - set(row))
        else:
            missing = sorted(VECTOR_TRIAL_KEYS - set(row))
        if missing:
            errors.append(f"line {lineno}: missing keys {missing}")
        if row.get("module") == "04_nautilus_exec" and not isinstance(row.get("metrics"), dict):
            errors.append(f"line {lineno}: metrics is not an object")
        rows.append(row)
    if not rows:
        errors.append("no experiment rows")
    ids = [r["experiment_id"] for r in rows if r.get("experiment_id")]
    if len(ids) != len(set(ids)):
        errors.append("duplicate experiment_id values")
    return {"rows": len(rows), "errors": errors, "ok": not errors}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("path", nargs="?", default="EXPERIMENTS.jsonl")
    args = parser.parse_args(argv)
    try:
        result = verify(Path(args.path))
    except Exception as exc:
        print(json.dumps({"ok": False, "errors": [str(exc)]}, sort_keys=True))
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
