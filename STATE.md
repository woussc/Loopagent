# Loopagent state

Updated: 2026-12-16 UTC

## Repository state

- Branch under review: `session-4-nautilus-orchestrator`.
- Bootstrap caveat: the repository was empty when this branch started. `01_data`, `02_research`, and `03_auditor_skfolio` are minimal verified scaffolds created so module 04 has deterministic inputs.
- `03_auditor_skfolio/results/approved_strategies.json` is vendored from the inspected `origin/session-3-auditor-skfolio` artifact; its `approved_strategies` array is empty, so execution uses the verified fallback volatility-targeted momentum strategy.
- Exact execution engine pin: `nautilus_trader==2.0.0rc11` (latest published v2 RC at implementation time; no stable v2 was published).
- Execution remains paper-only. Live routing is intentionally unimplemented.

## Current verifier metrics

Source: `04_nautilus_exec/execution_stress_report.json` generated from deterministic seed `734`, 120 rows.

- Vectorized reference Sharpe: `2.183450065862034`
- Best event-driven Sharpe: `2.2049234546241356`
- PBO proxy: `0.0`
- DSR proxy: `0.9328877062439163` for the best `2_tick_delayed_2x_fee` candidate across the 9 trials in the current verifier batch
- Best dead-band by case: `0.06` for all three friction cases
- Best Sharpe by case:
  - `0_tick_baseline`: `2.2049234546241356`
  - `1_tick_beyond_spread`: `2.182630300471024`
  - `2_tick_delayed_2x_fee`: `2.1392619288187005`
- Minimum observed Sharpe decay across all iterations: `-0.021473388762101475`
- Maximum observed Sharpe decay across all iterations: `0.10456125645687031`

## Target gate

Current target helper: Sharpe `>= 0.8`, PBO `<= 0.5`.

- Sharpe target: met
- PBO target: met
- Watchdog weekly trigger uses `--spawn-if-met` deliberately so the loop remains continuous; the target state is still embedded in the next-session prompt.

## Operational status

- `pytest`: 26 tests passed locally after autonomy/orchestrator hardening and DSR instrumentation.
- `EXPERIMENTS.jsonl`: 18 execution iterations recorded across two append-only stress-matrix runs.
- Risk audit JSONL files: persisted under `04_nautilus_exec/artifacts/risk_audits/`.
- GitHub watchdog: ready; weekly Devin spawning activates only when `DEVIN_API_KEY` secret and `DEVIN_ORG_ID` variable are configured and the workflow is merged to `main`.
- Optional auto-merge: guarded by repository variable `ENABLE_AUTO_MERGE=true`, restricted to same-repository Devin-authored PRs, and blocked unless `verify-loop` passes and literal `PAPER_ONLY = True` is verified.
- Orchestrator hard stops: automatic spawning stops once all gates pass (`DSR >= 0.95`, `PBO <= 0.30`, positive 2-tick delayed-fill stress result) or after more than 500 trials without a pass.
- Child-session prompt: prepends `AUTONOMY_POLICY.md`, `program.md`, `STATE.md`, and `NEXT_HYPOTHESES.md` and instructs sessions not to pause for permission on fixes, review comments, or hypothesis selection.
- Native Devin Automation config: ready at `orchestrator/devin_automation_config.json`, not yet created in the Devin org.

## Safety constraints for the next session

1. Keep `PAPER_ONLY=True` and do not implement live routing.
2. Preserve the one-bar shift in vectorized research and `tests/test_no_leakage.py`.
3. Do not use Freqtrade's backtester; use it only as an operations reference.
4. Inspect installed NautilusTrader v2 stubs before changing execution APIs.
5. Append experiments; do not rewrite historical `EXPERIMENTS.jsonl` rows except during an explicitly documented regeneration.
