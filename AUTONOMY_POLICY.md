# Loopagent Autonomy Policy

Loopagent is expected to operate without human-in-the-loop pauses inside a run, whether it is running in GitHub Actions, locally, in Docker, or through an optional legacy external agent.

Never pause to ask for permission on bug fixes, review comments, or hypothesis selection; resolve deterministically, test, commit only verified improvements, and exit cleanly when CI is green.

Autonomy boundaries:

- Keep `PAPER_ONLY = True`; live order routing is forbidden.
- Do not commit or expose credentials.
- Do not weaken or bypass leakage, risk, audit, or CI gates.
- Mutate only the approved mutation surface for each loop: numeric constants in `04_nautilus_exec/strategy_candidate.py` for the execution runner, or audited low-degree structural templates inside the vector candidate's hyphenated `EVOLVE-BLOCK` for `01_autoresearch_vector`. Wider code mutation requires explicit human approval.
- Do not merge unless the repository's guarded auto-merge workflow is explicitly enabled and performs it.
- Resolve review findings autonomously when they are valid; reject only with concrete evidence.
- Choose the next hypothesis deterministically from `NEXT_HYPOTHESES.md`: highest priority, then oldest unresolved item.
- Missing LLM credentials are not a blocker: fall back to `rule_based` mutation at zero API cost.
- If blocked by missing external access, document the blocker, push any safe progress, and exit rather than waiting indefinitely.
