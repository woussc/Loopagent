# Loopagent

Loopagent is a controlled-autonomy quantitative research loop: deterministic market data, vectorized research, an execution verifier, risk guardrails, CI self-audit, and a Devin orchestration path for clean-context follow-up sessions.

> Repository bootstrap note: this repository was empty when `session-4-nautilus-orchestrator` started. During implementation, upstream session branches appeared; this branch vendors the inspected `origin/session-3-auditor-skfolio` copy of `03_auditor_skfolio/results/approved_strategies.json`. Its `approved_strategies` array is empty, so the execution adapter uses its verified fallback strategy.

## Architecture

| Module | Purpose |
|---|---|
| `01_data/` | Deterministic OHLCV generation/loading and schema validation. |
| `02_research/` | Vectorized no-lookahead reference backtest; weights are shifted one bar. |
| `03_auditor_skfolio/` | Approved-strategy scaffold, target checks, and lightweight PBO proxy. |
| `04_nautilus_exec/` | NautilusTrader v2 event-driven catalog, strategy adapter, friction stress verifier, and controlled-autonomy risk guardrails. |
| `.github/workflows/loop_watchdog.yml` | Push/PR/weekly CI watchdog: tests, leakage checks, ledger verification, cleanup, health summary, optional weekly Devin session trigger, and guarded auto-merge. |
| `orchestrator/` | Experiment ledger verification, artifact cleanup, health summary, hard-stop safety gates, and Devin v3 session/automation trigger script. |

## Exact dependency pin

`nautilus_trader==2.0.0rc11` is pinned in `requirements.txt`. This is the newest v2 release candidate published to PyPI at implementation time; no stable `2.x` release was published. The implementation was written against the installed package and type stubs (`nautilus_trader/*/__init__.pyi`) and cross-checked with the upstream `nautechsystems/nautilus_trader` examples.

Freqtrade was inspected only for operating patterns, not for backtesting logic:

| Freqtrade pattern | Loopagent implementation |
|---|---|
| `dry_run` default | `PAPER_ONLY=True`; live order routing raises if disabled. |
| `live_retrain_hours` / `train_period_days` adaptive cadence | Weekly watchdog/orchestrator evaluates current Sharpe/PBO state before constructing the next-session prompt. |
| Telegram `enabled`/`token`/`chat_id` alert shape | Alerts are credential-free by default through GitHub step summaries; optional Devin Automation notification blocks can be configured outside the repo without committing tokens. |
| Exchange operational separation | NautilusTrader remains the only execution/backtest engine. |

## Current verified execution result

Generated with deterministic seed `734`, 120 daily bars, paper-only execution, and NautilusTrader `2.0.0rc11`:

| Stress case | Best dead-band | Event Sharpe | Sharpe decay | Turnover | Fills |
|---|---:|---:|---:|---:|---:|
| 0 tick baseline | 0.06 | 2.205 | -0.021 | 5.04x | 48 |
| 1 tick beyond spread | 0.06 | 2.183 | 0.001 | 5.04x | 48 |
| 2 ticks + 2x fees + 1-bar delayed fill | 0.06 | 2.139 | 0.044 | 5.03x | 48 |

The vectorized reference Sharpe is `2.183` after matching the next-close entry timing; the latest multiple-testing-adjusted DSR proxy is `0.933` with PBO proxy `0.0`, so the strict `DSR >= 0.95` success gate is not yet met. The verifier iterates dead-bands `0.00`, `0.03`, and `0.06`, selects the lowest Sharpe decay per stress case, and appends every trial to `EXPERIMENTS.jsonl`. Full details are in `04_nautilus_exec/REPORT.md` and `04_nautilus_exec/execution_stress_report.json`.

## Local verification runbook

PowerShell on Windows:

```powershell
git clone https://github.com/woussc/Loopagent.git
cd Loopagent
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pytest -q
python -m 04_nautilus_exec.execution_verifier --rows 120
python orchestrator/verify_experiments.py EXPERIMENTS.jsonl
python orchestrator/spawn_next_session.py
```

macOS/Linux or Git Bash:

```bash
git clone https://github.com/woussc/Loopagent.git
cd Loopagent
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pytest -q
python -m 04_nautilus_exec.execution_verifier --rows 120
python orchestrator/verify_experiments.py EXPERIMENTS.jsonl
python orchestrator/spawn_next_session.py
```

The final orchestrator command is a safe dry run by default. It prints the exact v3 endpoint and payload without spawning a session.

## Activate hands-free scheduled looping

### 1. Configure GitHub Actions variables/secrets

In GitHub: **Settings → Secrets and variables → Actions**.

Add:

- Secret `DEVIN_API_KEY`: a Devin service-user or personal API token permitted to create sessions and manage organization automations.
- Variable `DEVIN_ORG_ID`: the organization ID shown in Devin API settings. For this organization it is `org-4511980d60d641428348fe97640ed12c`.
- Optional variable `ENABLE_AUTO_MERGE=true`: enables the guarded squash-merge job for Devin-authored PRs after `verify-loop` passes. Omit it or set any other value to keep manual merging.

### 2. Merge the watchdog workflow to `main`

GitHub Actions weekly schedules run from the default branch. Merge the PR containing `.github/workflows/loop_watchdog.yml` into `main`. The workflow then:

1. runs on every push and PR;
2. runs weekly at `0 13 * * 1` UTC;
3. runs the full pytest suite including `tests/test_no_leakage.py`;
4. verifies `EXPERIMENTS.jsonl` integrity;
5. cleans stale temporary artifacts;
6. posts a GitHub step-summary health report;
7. on weekly runs only, calls `orchestrator/spawn_next_session.py --execute --spawn-if-met` when the credentials above exist.

No API key is committed. Push and PR validation remain safe even when secrets are absent.

When `ENABLE_AUTO_MERGE=true`, the `auto-merge` job runs only for same-repository Devin-authored PRs after `verify-loop` succeeds. Because `verify-loop` runs the full pytest suite, `tests/test_no_leakage.py` must already be green. The job then parses `04_nautilus_exec/risk_guardrails.py` and refuses to merge unless `PAPER_ONLY = True` is an explicit literal before squash-merging.

Spawned-session prompts prepend `AUTONOMY_POLICY.md`, `program.md`, `STATE.md`, and `NEXT_HYPOTHESES.md`, and instruct child sessions never to pause for permission on bug fixes, review comments, or hypothesis selection. The orchestrator hard-stops automatic spawning when either hard gate is reached: a strategy passes all gates (`DSR >= 0.95`, `PBO <= 0.30`, and a positive 2-tick delayed-fill stress result), or more than 500 trials occur without such a pass.

### 3. Optionally create the native recurring Devin Automation

The GitHub weekly trigger above is the canonical hands-free path because it re-evaluates the hard-stop gates before every spawn. The static native Devin Automation cannot re-evaluate repo state by itself; do not use it as the primary loop unless a repo-readable preflight credential is configured for that automation.

The repository includes a ready-to-enable v3 Automation payload at `orchestrator/devin_automation_config.json` using `schedule:recurring` with RRULE `FREQ=WEEKLY;BYDAY=MO;BYHOUR=13;BYMINUTE=0` and action type `start_session`.

PowerShell:

```powershell
$env:DEVIN_ORG_ID="org-4511980d60d641428348fe97640ed12c"
$env:DEVIN_API_KEY="<paste-token-in-shell-only>"
python orchestrator/spawn_next_session.py --execute --create-automation --spawn-if-met
Remove-Item Env:DEVIN_API_KEY
```

Bash:

```bash
export DEVIN_ORG_ID="org-4511980d60d641428348fe97640ed12c"
export DEVIN_API_KEY="<paste-token-in-shell-only>"
python orchestrator/spawn_next_session.py --execute --create-automation --spawn-if-met
unset DEVIN_API_KEY
```

Use either the GitHub weekly trigger, the native Devin Automation, or both deliberately. Running both can create duplicate weekly sessions.

## Controlled-autonomy safety contract

- `PAPER_ONLY=True` is the default in `04_nautilus_exec/risk_guardrails.py`.
- Live routing is intentionally unimplemented; disabling paper-only raises `RuntimeError`.
- Position quantity, gross leverage, and daily turnover are hard-capped.
- A daily-loss kill switch flattens and halts new risk.
- Every order authorization, adjustment, rejection, day roll, and kill-switch event is written to JSONL under `04_nautilus_exec/artifacts/risk_audits/`.
- Risk-reducing exits are not resized upward; authorization can only reduce or reject order quantity.

## Reproducibility notes

- Deterministic dataset seed: `734`.
- Event-driven fills use deterministic synthetic books exactly 0, 1, or 2 ticks beyond best bid/ask.
- Stress case three doubles maker/taker fee-model rates and applies one bar of order-insert latency.
- `EXPERIMENTS.jsonl` is an append-only ledger intended for audit; regenerate it intentionally rather than editing rows in place.
