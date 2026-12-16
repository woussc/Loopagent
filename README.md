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

## Standalone autoresearch vector loop

`01_autoresearch_vector` is headless and does not require Devin. From the repository root on Linux, macOS, or Windows:

```bash
python -m pip install -r requirements.txt
python -m 01_autoresearch_vector.run_loop --iterations 10 --llm-provider none
```

`--iterations` means additional trials. `--llm-provider` accepts `gemini`, `openai`, `anthropic`, `ollama`, or `none`; `none` is the fully programmatic OpenEvolve-style mutation mode and needs no model credential. Hosted providers only choose among the audited low-degree structural templates. Optional model overrides are `LOOPAGENT_GEMINI_MODEL`, `LOOPAGENT_OPENAI_MODEL`, `LOOPAGENT_ANTHROPIC_MODEL`, `LOOPAGENT_OLLAMA_MODEL`, and `LOOPAGENT_OLLAMA_URL`.

The locked holdout is never run during normal iteration. Passing `--finalize` is the explicit one-time round-finalization control and consumes that round's locked-holdout evaluation.

## Qlib R&D loop quick start

```bash
python 02_qlib_rd_loop/build_qlib_data.py
python 02_qlib_rd_loop/rd_loop.py
```
