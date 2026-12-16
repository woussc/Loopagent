# Loopagent Autonomy Policy

Child Devin sessions are expected to operate without human-in-the-loop pauses inside a run.

Never pause to ask for permission on bug fixes, review comments, or hypothesis selection; resolve deterministically, push, and exit cleanly when CI is green.

Autonomy boundaries:

- Keep `PAPER_ONLY = True`; live order routing is forbidden.
- Do not commit or expose credentials.
- Do not weaken or bypass leakage, risk, audit, or CI gates.
- Do not merge unless the repository's guarded auto-merge workflow is explicitly enabled and performs it.
- Resolve review findings autonomously when they are valid; reject only with concrete evidence.
- Choose the next hypothesis deterministically from `NEXT_HYPOTHESES.md`: highest priority, then oldest unresolved item.
- If blocked by missing credentials or external access, document the blocker, push any safe progress, and exit rather than waiting indefinitely.
