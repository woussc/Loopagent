from __future__ import annotations

import argparse
import json
import os
from pathlib import Path


def build_summary(root: Path) -> str:
    verify = json.loads((root / "orchestrator/last_verify.json").read_text(encoding="utf-8")) if (root / "orchestrator/last_verify.json").exists() else None
    report_path = root / "04_nautilus_exec/execution_stress_report.json"
    lines = ["# Loopagent watchdog health", ""]
    if verify:
        lines.append(f"- EXPERIMENTS.jsonl: {'OK' if verify.get('ok') else 'FAILED'} ({verify.get('rows', 0)} rows)")
    else:
        lines.append("- EXPERIMENTS.jsonl: verification output unavailable")
    if report_path.exists():
        report = json.loads(report_path.read_text(encoding="utf-8"))
        summary = report.get("summary", {})
        lines.extend(
            [
                f"- Best event-driven Sharpe: {float(summary.get('best_sharpe', 0.0)):.3f}",
                f"- PBO proxy: {float(summary.get('pbo', 1.0)):.3f}",
                f"- Min/max Sharpe decay: {float(summary.get('min_sharpe_decay', 0.0)):.3f} / {float(summary.get('max_sharpe_decay', 0.0)):.3f}",
                f"- Paper-only: {report.get('metadata', {}).get('paper_only')}",
            ]
        )
    else:
        lines.append("- Execution stress report: missing")
    lines.append("- Watchdog cleanup: completed")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=".")
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()
    summary = build_summary(root)
    output = os.environ.get("GITHUB_STEP_SUMMARY")
    if output:
        Path(output).write_text(summary, encoding="utf-8")
    print(summary)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
