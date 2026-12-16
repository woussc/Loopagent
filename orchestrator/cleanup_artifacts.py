from __future__ import annotations

import argparse
import json
import shutil
import time
from pathlib import Path

TEMP_NAMES = {"tmp", ".cache", ".pytest_cache", "__pycache__"}
TEMP_SUFFIXES = {".tmp", ".pyc", ".pyo"}


def cleanup(root: Path, max_age_days: int = 7, dry_run: bool = False) -> dict:
    cutoff = time.time() - max_age_days * 86_400
    removed: list[str] = []
    skipped: list[str] = []
    for path in sorted(root.rglob("*")):
        if ".git" in path.parts:
            continue
        is_temp_dir = path.is_dir() and path.name in TEMP_NAMES
        is_temp_file = path.is_file() and path.suffix in TEMP_SUFFIXES
        if not (is_temp_dir or is_temp_file):
            continue
        try:
            stale = path.stat().st_mtime < cutoff or path.name in {".pytest_cache", "__pycache__"}
        except FileNotFoundError:
            continue
        if not stale:
            skipped.append(str(path.relative_to(root)))
            continue
        removed.append(str(path.relative_to(root)))
        if not dry_run:
            if path.is_dir():
                shutil.rmtree(path, ignore_errors=True)
            else:
                path.unlink(missing_ok=True)
    return {"removed": removed, "skipped": skipped, "dry_run": dry_run, "count": len(removed)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=".")
    parser.add_argument("--max-age-days", type=int, default=7)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    print(json.dumps(cleanup(Path(args.root).resolve(), args.max_age_days, args.dry_run), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
