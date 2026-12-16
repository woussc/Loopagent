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
python -m pytest tests -q
python 02_qlib_rd_loop/rd_loop.py --help
```

## Qlib R&D loop quick start

```bash
python 02_qlib_rd_loop/build_qlib_data.py
python 02_qlib_rd_loop/rd_loop.py
```

Headless future factor-evolution rounds can run without Devin or LLM spend. Relative paths are resolved from the repository root, so the same command works on Linux CI, macOS, Windows, or an orchestrator subprocess:

```bash
python 02_qlib_rd_loop/rd_loop.py \
  --rounds 1 \
  --llm-provider none \
  --output-signals 02_qlib_rd_loop/results/ml_signals_v2.parquet \
  --skip-baseline \
  --skip-final \
  --no-auto-git
```

`--llm-provider` also accepts `gemini`, `openai`, `anthropic`, or `ollama`; if an API/local provider is unavailable, the run explicitly falls back to deterministic programmatic expression mutations and records that fallback in the round rationale. The manual GitHub Actions workflow `.github/workflows/qlib-rd-loop.yml` can build the public dataset and execute the same headless loop.

The frozen downstream model contract is exported at `02_qlib_rd_loop/results/production_model_spec.json`; regenerate it without touching Qlib data or holdout locks via:

```bash
python 02_qlib_rd_loop/rd_loop.py --export-production-spec-only
```
