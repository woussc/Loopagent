# Loopagent

Loopagent is a controlled-autonomy quantitative research loop: deterministic market data, vectorized research, hostile audit checks, a NautilusTrader execution verifier, risk guardrails, and a provider-agnostic autonomous mutation runner. It runs without Devin in GitHub Actions, locally, or in Docker.

> Repository integration note: the vector-research loop, hostile skfolio auditor, and Nautilus execution verifier were built in concurrent sessions and are now integrated. The auditor artifact `03_auditor_skfolio/results/approved_strategies.json` currently has an empty `approved_strategies` array, so the execution adapter uses its verified fallback strategy.

## Architecture

| Module | Purpose |
|---|---|
| `01_data/` | Deterministic OHLCV generation/loading and schema validation. |
| `01_autoresearch_vector/` | Frozen vectorbt/quantstats evaluator, data loader, low-degree structural mutation loop, and evidence-linked vector strategy candidate. |
| `02_research/` | Vectorized no-lookahead reference backtest; weights are shifted one bar. |
| `03_auditor_skfolio/` | Hostile statistical auditor: leakage red-team, exact-trial DSR/CPCV-PBO gates, random-null benchmark, skfolio allocator stress loop, and approved-strategy verdict artifacts. |
| `04_nautilus_exec/` | NautilusTrader v2 event-driven catalog, strategy adapter, friction stress verifier, and controlled-autonomy risk guardrails. |
| `.github/workflows/loop_watchdog.yml` | Push/PR verification plus weekly/manual autonomous loop on `ubuntu-latest`; no `DEVIN_API_KEY` is required. |
| `orchestrator/` | Provider-agnostic autonomous runner, experiment ledger verification, artifact cleanup, health summary, hard-stop gates, and optional legacy Devin script. |

## Session topology

1. `01_autoresearch_vector/` — upstream research and signal generation.
2. `02_qlib_rd_loop/` — Qlib binary-data construction, machine-learning research iterations, factor evolution, and experiment logging.
3. `03_auditor_skfolio/` — hostile statistical auditing, leakage red-teaming, overfit gates, and portfolio/tail-risk allocation.
4. `04_nautilus_exec/` — event-driven execution verification and paper-only risk guardrails.

The auditor is intentionally independent from upstream generation code. It discovers upstream artifacts when present and otherwise runs a deterministic public-ETF harness so validation is executable end to end.

## Standalone autoresearch vector loop

`01_autoresearch_vector` is headless and does not require Devin. From the repository root on Linux, macOS, or Windows:

```bash
python -m pip install -r requirements.txt
python -m 01_autoresearch_vector.run_loop --iterations 10 --llm-provider none
```

`--iterations` means additional trials. `--llm-provider` accepts `gemini`, `openai`, `anthropic`, `ollama`, or `none`; `none` is the fully programmatic OpenEvolve-style mutation mode and needs no model credential. Hosted providers only choose among audited low-degree structural templates. Optional model overrides are `LOOPAGENT_GEMINI_MODEL`, `LOOPAGENT_OPENAI_MODEL`, `LOOPAGENT_ANTHROPIC_MODEL`, `LOOPAGENT_OLLAMA_MODEL`, and `LOOPAGENT_OLLAMA_URL`.

The vector locked holdout is never run during normal iteration. Passing `--finalize` is the explicit one-time round-finalization control and consumes that round's locked-holdout evaluation. Round 2 evidence is frozen; no round-v3 holdout evidence exists.

## Exact dependency pin

`nautilus_trader==2.0.0rc11` is pinned in `requirements.txt`. This is the newest v2 release candidate published to PyPI at implementation time; no stable `2.x` release was published. The implementation was written against the installed package and type stubs (`nautilus_trader/*/__init__.pyi`) and cross-checked with the upstream `nautechsystems/nautilus_trader` examples.

Freqtrade was inspected only for operating patterns, not for backtesting logic:

| Freqtrade pattern | Loopagent implementation |
|---|---|
| `dry_run` default | `PAPER_ONLY=True`; live order routing raises if disabled. |
| `live_retrain_hours` / `train_period_days` adaptive cadence | Weekly/manual autonomous runner re-evaluates hard-stop state before every mutation. |
| Telegram `enabled`/`token`/`chat_id` alert shape | Alerts are credential-free through GitHub step summaries and PRs; no alert tokens are committed. |
| Exchange operational separation | NautilusTrader remains the only execution/backtest engine. |

## Current verified execution result

Generated with deterministic seed `734`, 120 daily bars, paper-only execution, and NautilusTrader `2.0.0rc11`:

| Stress case | Best dead-band | Event Sharpe | Sharpe decay | Turnover | Fills |
|---|---:|---:|---:|---:|---:|
| 0 tick baseline | 0.06 | 2.205 | -0.021 | 5.04x | 48 |
| 1 tick beyond spread | 0.06 | 2.183 | 0.001 | 5.04x | 48 |
| 2 ticks + 2x fees + 1-bar delayed fill | 0.06 | 2.139 | 0.044 | 5.03x | 48 |

The vectorized reference Sharpe is `2.183` after matching the next-close entry timing; the latest multiple-testing-adjusted DSR proxy is `0.933` with PBO proxy `0.0`, so the strict `DSR >= 0.95` success gate is not yet met. The verifier iterates dead-bands `0.00`, `0.03`, and `0.06`, selects the lowest Sharpe decay per stress case, and appends every trial to `EXPERIMENTS.jsonl`. Full details are in `04_nautilus_exec/REPORT.md` and `04_nautilus_exec/execution_stress_report.json`.

## Hostile auditor quick start

```bash
python -m pytest 03_auditor_skfolio/tests -q
python 03_auditor_skfolio/loop_runner.py --audit-only
```

The gatekeeper is fail-closed by default: it exits non-zero when a hard gate rejects the audited strategy, after writing all evidence artifacts. Use `--audit-only` when generating diagnostics without enforcing the gate.

## 5-step Devin-free activation guide

### 1. Clone and install

Windows PowerShell:

```powershell
git clone https://github.com/woussc/Loopagent.git
cd Loopagent
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Linux/macOS/Git Bash:

```bash
git clone https://github.com/woussc/Loopagent.git
cd Loopagent
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Or use `make setup`, or Docker:

```bash
docker build -t loopagent:local .
```

### 2. Choose a provider

No key is required for the zero-cost deterministic fallback:

```bash
export LLM_PROVIDER=rule_based   # PowerShell: $env:LLM_PROVIDER="rule_based"
python orchestrator/autonomous_runner.py
```

For an LLM-backed run locally, set one provider and its key, for example:

```bash
export LLM_PROVIDER=gemini
export GEMINI_API_KEY="<paste-token-in-shell-only>"
python orchestrator/autonomous_runner.py --execute
unset GEMINI_API_KEY
```

Supported providers are `gemini`, `openai`, `anthropic`, `openrouter`, `ollama`, and `rule_based`. Missing or invalid API output falls back deterministically to `rule_based`.

### 3. Configure GitHub for cloud automation

Merge this branch's workflow to `main` because scheduled GitHub Actions run from the default branch. Then open **Settings â†’ Secrets and variables â†’ Actions** and add either or both of:

- Secret `GEMINI_API_KEY`
- Secret `OPENAI_API_KEY`

Optionally add variable `LLM_PROVIDER` (`gemini`, `openai`, `anthropic`, `openrouter`, or `rule_based`). If no secret is present, omit it or use `rule_based`; the loop still runs at zero API cost. Optionally set `ENABLE_AUTO_MERGE=true` to squash-merge passing same-repository automation PRs after verification and the literal `PAPER_ONLY = True` check.

`ANTHROPIC_API_KEY` and `OPENROUTER_API_KEY` secrets are also supported if those providers are selected.

### 4. Run or schedule the loop

Manual cloud run: **Actions â†’ loop-watchdog â†’ Run workflow**, optionally selecting a provider. Weekly cloud run: automatic every Monday at 13:00 UTC. The GitHub job runs `orchestrator/autonomous_runner.py` directly on `ubuntu-latest` and uses only `GITHUB_TOKEN` to push winning `auto-loop/run-<timestamp>` branches and open PRs.

Local commands:

```bash
make audit          # pytest + experiment-ledger verification
make stress-test    # deterministic Nautilus 0/1/2-tick stress matrix
make run-loop       # one local mutation/evaluation cycle
```

Windows without `make` can use:

```powershell
python -m pytest -q
python orchestrator/verify_experiments.py EXPERIMENTS.jsonl
python -m 04_nautilus_exec.execution_verifier --rows 120
python orchestrator/autonomous_runner.py --execute
```

Docker:

```bash
docker run --rm -e LLM_PROVIDER -e GEMINI_API_KEY -e OPENAI_API_KEY loopagent:local
```

### 5. Inspect results

Each run prints a JSON outcome: `skipped`, `discarded`, or `winner`. Winners update `EXPERIMENTS.jsonl`, `STATE.md`, `04_nautilus_exec/execution_stress_report.json`, and `04_nautilus_exec/REPORT.md`, then commit on an `auto-loop/run-<timestamp>` branch. Losers and candidates that fail full verification restore the candidate code/report but still commit their append-only experiment and risk-audit evidence so the 500-trial hard stop counts every executed backtest. The rolling `auto-loop/evidence` branch consolidates those evidence rows and audit files even before any winner PR merges, and subsequent local/cloud runs read it when enforcing the cumulative trial cap. In GitHub Actions, branches are pushed with `GITHUB_TOKEN`; only winners open PRs. If `ENABLE_AUTO_MERGE=true`, the same verified job attempts a head-SHA-pinned squash merge immediately because PRs opened by `GITHUB_TOKEN` do not reliably trigger separate pull-request workflows.

## Autonomous-runner safety contract

The runner reads `AUTONOMY_POLICY.md`, `program.md`, `STATE.md`, and `NEXT_HYPOTHESES.md` before proposing a mutation. It accepts only numeric constant assignments inside `EVOLVE-BLOCK` in `04_nautilus_exec/strategy_candidate.py`; arbitrary LLM-generated executable code is rejected by AST validation.

Automatic iteration stops before mutation when either hard stop is reached:

- all success gates pass: `DSR >= 0.95`, `PBO <= 0.30`, and the 2-tick delayed-fill stress candidate has positive finite Sharpe with nonzero fills;
- more than 500 cumulative trials occur without all gates passing.

`PAPER_ONLY = True` is verified by AST before execution. Live routing is intentionally unimplemented; disabling paper-only raises `RuntimeError`.

## Controlled-autonomy trading-risk contract

- Position quantity, gross leverage, and daily turnover are hard-capped.
- A daily-loss kill switch flattens and halts new risk.
- Every order authorization, adjustment, rejection, day roll, and kill-switch event is written to JSONL under `04_nautilus_exec/artifacts/risk_audits/`.
- Risk-reducing exits are not resized upward; authorization can only reduce or reject order quantity.

## Legacy Devin compatibility

`orchestrator/legacy_devin.py` remains only as an optional legacy reference. The canonical loop does not use Devin, `.devin/blueprint.yaml`, or any Devin credentials.

## Reproducibility notes

- Deterministic dataset seed: `734`.
- Event-driven fills use deterministic synthetic books exactly 0, 1, or 2 ticks beyond best bid/ask.
- Stress case three doubles maker/taker fee-model rates and applies one bar of order-insert latency.
- `EXPERIMENTS.jsonl` is an append-only ledger intended for audit; regenerate it intentionally rather than editing rows in place.
