# Loopagent

Autonomous research, validation, and portfolio-construction loops built on public market data, Qlib, and RD-Agent-style experiment feedback.

## Session topology

1. `01_autoresearch_vector/` — upstream research and signal generation.
2. `02_qlib_rd_loop/` — Qlib binary-data construction, machine-learning research iterations, factor evolution, and experiment logging.
3. `03_auditor_skfolio/` — hostile statistical auditing, leakage red-teaming, overfit gates, and portfolio/tail-risk allocation.

The auditor is intentionally independent from upstream generation code. It discovers upstream artifacts (`signals_v1.parquet`, `ml_signals_v2.parquet`, `EXPERIMENTS.jsonl`) when present and otherwise runs a deterministic public-ETF harness so validation is always executable end to end.

## Quick start

```bash
python -m pip install -r requirements.txt
python -m pytest 03_auditor_skfolio/tests -q
python 03_auditor_skfolio/gatekeeper_cli.py --quick
```

The gatekeeper is fail-closed by default: it exits non-zero when a hard gate rejects the audited strategy, after writing all evidence artifacts. Use `--audit-only` when generating diagnostics without enforcing the gate.

## Qlib R&D loop quick start

```bash
python 02_qlib_rd_loop/build_qlib_data.py
python 02_qlib_rd_loop/rd_loop.py
```
