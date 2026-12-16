# Loopagent Autonomy Policy

Loopagent is self-governing. Every research, validation, execution-verification, and auditor agent must apply these rules deterministically without waiting for human confirmation during normal research operation, whether running in GitHub Actions, locally, in Docker, or through an optional legacy external agent.

## 1. Non-interruption rule

Agents must never pause for human confirmation before:

- running research iterations, execution verification, or auditor loops;
- fixing failing tests, data defects, leakage defects, timing defects, accounting defects, or valid review findings;
- selecting the next hypothesis deterministically from `NEXT_HYPOTHESES.md`;
- committing and pushing research branches or PR branches;
- writing diagnostic feedback into `STATE.md`, `NEXT_HYPOTHESES.md`, or `EXPERIMENTS.jsonl`.

Agents may stop only for missing external access after safe progress has been pushed, destructive actions outside the research workspace, live-trading authority, legal/compliance gates, or explicit user instructions that contradict this policy.

## 2. Safety boundaries

- Keep `PAPER_ONLY = True`; live order routing is forbidden.
- Do not commit or expose credentials.
- Do not weaken or bypass leakage, risk, audit, or CI gates.
- Mutate only the approved mutation surface for each loop: numeric constants in `04_nautilus_exec/strategy_candidate.py` for the execution runner, or audited low-degree structural templates inside the vector candidate's hyphenated `EVOLVE-BLOCK` for `01_autoresearch_vector`. Wider strategy-code mutation requires explicit human approval; this boundary does not prevent agents from fixing defects in research infrastructure.
- Do not merge unless the repository's guarded auto-merge workflow is explicitly enabled and performs it.
- Missing LLM credentials are not a blocker: use the deterministic zero-cost `rule_based` fallback.
- Resolve review findings autonomously when valid; reject only with concrete evidence.

## 3. Data, leakage, and timing defect protocol

When a data, leakage, lookahead, timestamp, execution-timing, or accounting bug is found, the responsible agent must:

1. fail closed immediately and treat affected results as invalid;
2. auto-fix the root cause with the smallest general-purpose change;
3. mark the prior affected experiment as `invalidated_bug` in `EXPERIMENTS.jsonl` by appending an append-only invalidation row containing:
   - `event: "invalidated_bug"`
   - `invalidates_experiment_id`
   - `invalidation_reason`
   - `fix_commit`
   - `timestamp`
4. allow at most one superseding locked-holdout run for the same strategy candidate, recorded with:
   - `event: "superseding_holdout_run"`
   - `supersedes_experiment_id`
   - `invalidation_reason`
   - `holdout_run_sequence: 1`
5. rerun the leakage/timing tests and the full auditor;
6. commit and auto-push the fix and corrected evidence.

No more than one superseding locked-holdout run is permitted for the same invalidated candidate. If the superseding run also reveals a data/leakage/timing defect, the candidate is permanently rejected and future work must branch from a new hypothesis rather than repeatedly reopening the same holdout.

## 4. Zero-approval remediation protocol

When a valid strategy audit ends with zero approved strategies, the auditor must automatically write exactly three concrete machine-readable remediation directives into the latest `NEXT_HYPOTHESES.md` feedback section before exiting.

Each directive must be valid JSON inside the section's `json` fence and must contain:

- `schema_version`
- `directive_id`
- `target_sessions`
- `action`
- `priority`
- `parameter_patch`
- `rationale`
- `evidence`
- `success_criteria`

The default directive actions are:

1. `reduce_turnover`
2. `add_regime_filter`
3. `cut_feature_count`

Session 1 and Session 2 agents must ingest the newest complete JSON directive block before choosing the next research iteration. They may mutate only the parameters or search constraints named in the directives unless the auditor itself is defective. Infrastructure or market-data errors must not generate fake strategy remediation; fix the auditor input first.

## 5. Autonomous loop protocol

The auditor loop must:

1. fetch or otherwise discover the newest available `signals_v1.parquet`, optional superseding `signals_v2.parquet`, `ml_signals_v2.parquet`, and `EXPERIMENTS.jsonl` from `main` or sibling session branches;
2. run the leakage red-team, multiple-testing overfit gate, and portfolio/tail-risk allocator loop;
3. update `approved_strategies.json`, `loop_verdict.json`, `REPORT.md`, `STATE.md`, `NEXT_HYPOTHESES.md`, and `EXPERIMENTS.jsonl`;
4. emit one structured JSON verdict for the orchestrator;
5. exit nonzero when hard gates reject, unless the caller intentionally requests audit-only diagnostics;
6. commit and push the resulting branch state without waiting for confirmation.

The execution/research loop must validate leakage-safe vectorized research, hostile audit gates, and NautilusTrader execution realism under the configured friction stress cases. It stops before mutation once all success gates pass or after more than 500 cumulative trials without such a pass.

## 6. Evidence integrity

- `EXPERIMENTS.jsonl` is append-only research evidence. Corrections are new invalidation or supersession rows, not destructive edits of prior evidence.
- Locked holdout data must never be used for model selection, CPCV training folds, feature selection, or trial comparison tables.
- Mutable branch code must not be executed by the auditor unless it has been pinned as a reviewed fixture and verified by hash.
- Incomplete, unknown-provenance, or synthetic market data must fail closed for upstream strategy audits rather than producing plausible but invalid metrics.
- Temporary caches may be deleted, but committed evidence ledgers must not be erased.
