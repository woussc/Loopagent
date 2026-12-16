"""Standalone headless entry point for the vector autoresearch loop.

Example:
    python -m 01_autoresearch_vector.run_loop --iterations 10 --llm-provider none

The iteration count is additional trials, not a cumulative trial target.  The
locked holdout is never evaluated unless `--finalize` is explicitly supplied.
"""

from __future__ import annotations

import argparse
import json
import multiprocessing as mp
import sys
from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent
if str(PACKAGE_DIR) not in sys.path:
    sys.path.insert(0, str(PACKAGE_DIR))

import mutation_providers  # noqa: E402
import research_loop  # noqa: E402


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run the standalone vector alpha-evolution research loop.")
    parser.add_argument("--iterations", type=int, default=10, help="number of additional trials to attempt")
    parser.add_argument("--llm-provider", choices=mutation_providers.PROVIDERS, default="none")
    parser.add_argument("--refresh", action="store_true", help="refresh cached market data before iteration")
    parser.add_argument(
        "--finalize",
        action="store_true",
        help="freeze the active round and consume its single locked-holdout evaluation",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.iterations < 0:
        raise SystemExit("--iterations must be non-negative")

    if args.iterations > 0:
        try:
            mutation_providers.assert_provider_configured(args.llm_provider)
        except RuntimeError as exc:
            raise SystemExit(str(exc)) from exc

    rows = research_loop.read_experiments()
    round_label = research_loop.current_round_label(rows)
    start_count = len(research_loop.trial_rows(rows))
    target_count = start_count + args.iterations

    if args.iterations == 0 and not args.finalize:
        print(
            json.dumps(
                {
                    "round": round_label,
                    "start_count": start_count,
                    "requested_additional_iterations": 0,
                    "completed": start_count,
                    "locked_holdout_consumed": False,
                },
                indent=2,
                sort_keys=True,
            )
        )
        return 0

    result = research_loop.autonomous_loop(
        iterations=target_count,
        refresh=args.refresh,
        llm_provider=args.llm_provider,
        finalize_round=args.finalize,
    )
    best = result.get("best") or {}
    print(
        json.dumps(
            {
                "round": round_label,
                "llm_provider": args.llm_provider,
                "start_count": start_count,
                "requested_additional_iterations": args.iterations,
                "completed": result["completed"],
                "best_experiment": best.get("experiment_id"),
                "best_validation_sharpe": (best.get("evaluation") or {}).get("validation", {}).get("Sharpe"),
                "locked_holdout_consumed": bool(args.finalize and result.get("final")),
                "final_commit": result.get("final_commit"),
            },
            indent=2,
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    mp.freeze_support()
    raise SystemExit(main())
