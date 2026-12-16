from __future__ import annotations

import argparse
import ast
import json
import os
import re
import subprocess
import sys
import urllib.request
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from importlib import import_module
from pathlib import Path
from typing import Any, Mapping

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from orchestrator.loop_gates import (  # noqa: E402
    DSR_MIN,
    MAX_TRIALS_WITHOUT_PASS,
    PBO_GATE_MAX,
    TWO_TICK_CASE,
    load_metrics,
    two_tick_stress_pass,
)

execution_verifier = import_module("04_nautilus_exec.execution_verifier")
strategy_adapter = import_module("04_nautilus_exec.strategy_adapter")

TARGET_REL = Path("01_autoresearch_vector/strategy_candidate.py")
START_MARKER = "# EVOLVE-BLOCK:START"
END_MARKER = "# EVOLVE-BLOCK:END"
EVIDENCE_BRANCH = "auto-loop/evidence"
PROVIDERS = {"gemini", "openai", "anthropic", "openrouter", "ollama", "rule_based"}

RULE_BASED_MUTATIONS = [
    {"lookback": 16, "volatility_lookback": 16, "target_volatility": 0.10, "max_weight": 0.90, "dead_band": 0.06},
    {"lookback": 24, "volatility_lookback": 20, "target_volatility": 0.12, "max_weight": 0.90, "dead_band": 0.06},
    {"lookback": 15, "volatility_lookback": 25, "target_volatility": 0.14, "max_weight": 0.95, "dead_band": 0.06},
    {"lookback": 30, "volatility_lookback": 20, "target_volatility": 0.10, "max_weight": 0.85, "dead_band": 0.06},
    {"lookback": 20, "volatility_lookback": 15, "target_volatility": 0.16, "max_weight": 0.90, "dead_band": 0.06},
]


@dataclass
class Proposal:
    params: dict[str, float | int]
    block: str
    source: str
    provider: str
    provider_error: str | None = None


@dataclass
class CommandResult:
    returncode: int
    stdout: str
    stderr: str


def read_text(path: Path, max_chars: int = 3_000) -> str:
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8")[:max_chars]


def autonomy_context(root: Path) -> str:
    parts = []
    for name in ("AUTONOMY_POLICY.md", "program.md", "STATE.md", "NEXT_HYPOTHESES.md"):
        parts.append(f"{name}:\n{read_text(root / name)}")
    return "\n\n".join(parts)


def extract_block(text: str) -> str:
    lines = text.splitlines()
    try:
        start = lines.index(START_MARKER)
        end = lines.index(END_MARKER, start + 1)
    except ValueError as exc:
        raise ValueError(f"missing {START_MARKER}/{END_MARKER}") from exc
    return "\n".join(lines[start + 1 : end])


def replace_block(text: str, block: str) -> str:
    lines = text.splitlines()
    try:
        start = lines.index(START_MARKER)
        end = lines.index(END_MARKER, start + 1)
    except ValueError as exc:
        raise ValueError(f"missing {START_MARKER}/{END_MARKER}") from exc
    replacement = block.strip("\n").splitlines()
    return "\n".join([*lines[: start + 1], *replacement, *lines[end:]]) + "\n"


def parse_constant_block(block: str) -> dict[str, float | int]:
    tree = ast.parse(block)
    values: dict[str, float | int] = {}
    for node in tree.body:
        if not isinstance(node, ast.Assign) or len(node.targets) != 1 or not isinstance(node.targets[0], ast.Name):
            raise ValueError("EVOLVE-BLOCK may contain only simple constant assignments")
        if not isinstance(node.value, ast.Constant) or isinstance(node.value.value, bool) or not isinstance(node.value.value, (int, float)):
            raise ValueError(f"{node.targets[0].id} must be a numeric constant")
        values[node.targets[0].id] = node.value.value
    return values


def validate_params(raw: Mapping[str, float | int]) -> dict[str, float | int]:
    required = {"LOOKBACK", "VOLATILITY_LOOKBACK", "TARGET_VOLATILITY", "MAX_WEIGHT", "BASE_DEAD_BAND", "MUTATION_INDEX"}
    missing = sorted(required - set(raw))
    if missing:
        raise ValueError(f"missing evolved constants: {missing}")
    params = {
        "lookback": int(raw["LOOKBACK"]),
        "volatility_lookback": int(raw["VOLATILITY_LOOKBACK"]),
        "target_volatility": float(raw["TARGET_VOLATILITY"]),
        "max_weight": float(raw["MAX_WEIGHT"]),
        "dead_band": float(raw["BASE_DEAD_BAND"]),
        "mutation_index": int(raw["MUTATION_INDEX"]),
    }
    if not 5 <= params["lookback"] <= 60:
        raise ValueError("LOOKBACK outside [5, 60]")
    if not 5 <= params["volatility_lookback"] <= 60:
        raise ValueError("VOLATILITY_LOOKBACK outside [5, 60]")
    if not 0.04 <= params["target_volatility"] <= 0.30:
        raise ValueError("TARGET_VOLATILITY outside [0.04, 0.30]")
    if not 0.20 <= params["max_weight"] <= 1.00:
        raise ValueError("MAX_WEIGHT outside [0.20, 1.00]")
    if not 0.0 <= params["dead_band"] <= 0.20:
        raise ValueError("BASE_DEAD_BAND outside [0.00, 0.20]")
    if params["mutation_index"] < 0:
        raise ValueError("MUTATION_INDEX must be non-negative")
    return params


def render_block(params: Mapping[str, float | int]) -> str:
    return "\n".join(
        [
            f"LOOKBACK = {int(params['lookback'])}",
            f"VOLATILITY_LOOKBACK = {int(params['volatility_lookback'])}",
            f"TARGET_VOLATILITY = {float(params['target_volatility']):.6g}",
            f"MAX_WEIGHT = {float(params['max_weight']):.6g}",
            f"BASE_DEAD_BAND = {float(params['dead_band']):.6g}",
            f"MUTATION_INDEX = {int(params['mutation_index'])}",
        ]
    )


def rule_based_params(current: Mapping[str, float | int], n_trials: int) -> dict[str, float | int]:
    mutation_index = int(current.get("mutation_index", 0)) + 1
    template = RULE_BASED_MUTATIONS[n_trials % len(RULE_BASED_MUTATIONS)]
    return {**template, "mutation_index": mutation_index}


def post_json(url: str, payload: dict[str, Any], headers: dict[str, str], timeout: int = 60) -> dict[str, Any]:
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", **headers},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as response:
        body = response.read().decode()
        return json.loads(body) if body else {}


def chat_completion(url: str, api_key: str, model: str, prompt: str, extra_headers: dict[str, str] | None = None) -> str:
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": "Return only the requested Python constant assignments."},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.2,
    }
    data = post_json(url, payload, {"Authorization": f"Bearer {api_key}", **(extra_headers or {})})
    return str(data["choices"][0]["message"]["content"])


def call_llm(provider: str, prompt: str, env: Mapping[str, str]) -> str:
    if provider == "gemini":
        key = env.get("GEMINI_API_KEY", "")
        if not key:
            raise RuntimeError("GEMINI_API_KEY is not set")
        model = env.get("GEMINI_MODEL", "gemini-2.0-flash")
        data = post_json(
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"temperature": 0.2}},
            {"x-goog-api-key": key},
        )
        return str(data["candidates"][0]["content"]["parts"][0]["text"])
    if provider == "openai":
        key = env.get("OPENAI_API_KEY", "")
        if not key:
            raise RuntimeError("OPENAI_API_KEY is not set")
        return chat_completion("https://api.openai.com/v1/chat/completions", key, env.get("OPENAI_MODEL", "gpt-4o-mini"), prompt)
    if provider == "anthropic":
        key = env.get("ANTHROPIC_API_KEY", "")
        if not key:
            raise RuntimeError("ANTHROPIC_API_KEY is not set")
        data = post_json(
            "https://api.anthropic.com/v1/messages",
            {
                "model": env.get("ANTHROPIC_MODEL", "claude-3-5-haiku-latest"),
                "max_tokens": 1200,
                "temperature": 0.2,
                "messages": [{"role": "user", "content": prompt}],
            },
            {"x-api-key": key, "anthropic-version": "2023-06-01"},
        )
        return "".join(str(part.get("text", "")) for part in data.get("content", []))
    if provider == "openrouter":
        key = env.get("OPENROUTER_API_KEY", "")
        if not key:
            raise RuntimeError("OPENROUTER_API_KEY is not set")
        return chat_completion(
            "https://openrouter.ai/api/v1/chat/completions",
            key,
            env.get("OPENROUTER_MODEL", "openai/gpt-4o-mini"),
            prompt,
        )
    if provider == "ollama":
        data = post_json(
            env.get("OLLAMA_HOST", "http://localhost:11434") + "/api/generate",
            {"model": env.get("OLLAMA_MODEL", "llama3.1"), "prompt": prompt, "stream": False},
            {},
        )
        return str(data.get("response", ""))
    raise RuntimeError(f"provider {provider!r} does not use an LLM API")


def assignment_lines(text: str) -> str:
    matches = re.findall(r"^[A-Z][A-Z0-9_]*\s*=\s*(?:\d+(?:\.\d+)?|\.\d+)\s*$", text, flags=re.MULTILINE)
    return "\n".join(matches)


def llm_block(provider: str, current_block: str, context: str, env: Mapping[str, str]) -> str:
    prompt = f"""You are mutating one bounded quantitative-research parameter block.

{context}

Current EVOLVE-BLOCK:
{current_block}

Return exactly six Python assignments for LOOKBACK, VOLATILITY_LOOKBACK, TARGET_VOLATILITY, MAX_WEIGHT, BASE_DEAD_BAND, and MUTATION_INDEX. Increment MUTATION_INDEX by 1. Respect these bounds: lookbacks 5..60 integers, target volatility 0.04..0.30, max weight 0.20..1.00, dead band 0..0.20. No prose, no fence, no other code.
"""
    answer = call_llm(provider, prompt, env).strip()
    if answer.startswith("```"):
        answer = re.sub(r"^```(?:python)?\s*", "", answer)
        answer = re.sub(r"\s*```$", "", answer).strip()
    if START_MARKER in answer and END_MARKER in answer:
        answer = extract_block(answer)
    try:
        parse_constant_block(answer)
        return answer
    except ValueError:
        extracted = assignment_lines(answer)
        parse_constant_block(extracted)
        return extracted


def propose(root: Path, provider: str, env: Mapping[str, str], n_trials: int) -> tuple[Proposal, str]:
    target = root / TARGET_REL
    original_text = target.read_text(encoding="utf-8")
    current_block = extract_block(original_text)
    current = validate_params(parse_constant_block(current_block))
    provider_error = None
    if provider != "rule_based":
        try:
            block = llm_block(provider, current_block, autonomy_context(root), env)
            params = validate_params(parse_constant_block(block))
            if int(params["mutation_index"]) <= int(current["mutation_index"]):
                raise ValueError("LLM did not increment MUTATION_INDEX")
            return Proposal(params=params, block=render_block(params), source="llm", provider=provider), original_text
        except Exception as exc:
            provider_error = f"{type(exc).__name__}: {exc}"
    params = rule_based_params(current, n_trials)
    return Proposal(params=params, block=render_block(params), source="rule_based", provider=provider, provider_error=provider_error), original_text


def paper_only_verified(root: Path) -> bool:
    tree = ast.parse((root / "04_nautilus_exec/risk_guardrails.py").read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(target, ast.Name) and target.id == "PAPER_ONLY" for target in node.targets):
            return isinstance(node.value, ast.Constant) and node.value.value is True
    return False


def run_command(args: list[str], cwd: Path, timeout: int = 240) -> CommandResult:
    proc = subprocess.run(args, cwd=cwd, text=True, capture_output=True, timeout=timeout)
    return CommandResult(proc.returncode, proc.stdout[-4000:], proc.stderr[-4000:])


def candidate_spec(params: Mapping[str, float | int]):
    return strategy_adapter.AdaptedStrategySpec(
        name=f"auto_candidate_m{int(params['mutation_index'])}",
        lookback=int(params["lookback"]),
        volatility_lookback=int(params["volatility_lookback"]),
        target_volatility=float(params["target_volatility"]),
        max_weight=float(params["max_weight"]),
        dead_band=float(params["dead_band"]),
        source=str(TARGET_REL),
    )


def evaluate_candidate(root: Path, params: Mapping[str, float | int], rows: int, seed: int, dead_bands: tuple[float, ...]) -> dict[str, Any]:
    return execution_verifier.run_stress_matrix(
        root,
        rows=rows,
        seed=seed,
        dead_bands=dead_bands,
        write_artifacts=True,
        strategy_spec=candidate_spec(params),
    )


def report_gate_metrics(report: dict[str, Any]) -> dict[str, Any]:
    summary = report.get("summary", {})
    best = report.get("stress_cases", {}).get(TWO_TICK_CASE, {}).get("best", {})
    return {
        "dsr": float(summary.get("dsr", 0.0) or 0.0),
        "pbo": float(summary.get("pbo", 1.0) if summary.get("pbo") is not None else 1.0),
        "stress_sharpe": float(best.get("event_sharpe", 0.0) or 0.0),
        "stress_fills": int(best.get("fills", 0) or 0),
        "stress_pass": two_tick_stress_pass(report),
        "all_gates_passed": bool(summary.get("dsr", 0.0) >= DSR_MIN and summary.get("pbo", 1.0) <= PBO_GATE_MAX and two_tick_stress_pass(report)),
    }


def candidate_improved(baseline: dict[str, Any], candidate: dict[str, Any]) -> bool:
    base = report_gate_metrics(baseline)
    cand = report_gate_metrics(candidate)
    if cand["all_gates_passed"] and not base["all_gates_passed"]:
        return True
    if not cand["stress_pass"]:
        return False
    if cand["pbo"] > min(PBO_GATE_MAX, base["pbo"] + 0.01):
        return False
    if cand["dsr"] > base["dsr"] + 0.0005:
        return True
    return bool(cand["all_gates_passed"] and cand["stress_sharpe"] > base["stress_sharpe"])


def git(root: Path, *args: str, check: bool = True) -> CommandResult:
    result = run_command(["git", *args], root)
    if check and result.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {result.stderr or result.stdout}")
    return result


def git_clean(root: Path) -> bool:
    tracked = git(root, "diff", "--quiet", check=False).returncode == 0
    staged = git(root, "diff", "--cached", "--quiet", check=False).returncode == 0
    return tracked and staged


def git_output(root: Path, *args: str) -> str | None:
    proc = subprocess.run(["git", *args], cwd=root, text=True, capture_output=True)
    return proc.stdout if proc.returncode == 0 else None


def git_ref_exists(root: Path, ref: str) -> bool:
    proc = subprocess.run(["git", "rev-parse", "--verify", "--quiet", ref], cwd=root, capture_output=True)
    return proc.returncode == 0


def remote_evidence_tip(root: Path) -> str | None:
    tip = git_output(root, "rev-parse", f"origin/{EVIDENCE_BRANCH}")
    return tip.strip() if tip else None


def evidence_refs(root: Path) -> list[str]:
    git(root, "fetch", "origin", f"+{EVIDENCE_BRANCH}:refs/remotes/origin/{EVIDENCE_BRANCH}", check=False)
    refs = []
    if git_ref_exists(root, EVIDENCE_BRANCH):
        refs.append(EVIDENCE_BRANCH)
    remote = f"origin/{EVIDENCE_BRANCH}"
    if git_ref_exists(root, remote) and remote not in refs:
        refs.append(remote)
    return refs


def jsonl_rows(text: str) -> dict[str, dict[str, Any]]:
    rows: dict[str, dict[str, Any]] = {}
    for line in text.splitlines():
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        row_id = row.get("experiment_id")
        if row_id:
            rows[str(row_id)] = row
    return rows


def experiment_rows_in_text(text: str) -> int:
    return sum(1 for row in jsonl_rows(text).values() if isinstance(row.get("metrics"), dict))


def hard_stop_status(metrics: Mapping[str, Any], n_trials: int) -> dict[str, Any]:
    dsr = float(metrics.get("dsr", 0.0) or 0.0)
    pbo = float(metrics.get("pbo", 1.0) if metrics.get("pbo") is not None else 1.0)
    stress_pass = bool(metrics.get("two_tick_stress_pass", False))
    all_gates_passed = dsr >= DSR_MIN and pbo <= PBO_GATE_MAX and stress_pass
    max_trials_exceeded = n_trials > MAX_TRIALS_WITHOUT_PASS and not all_gates_passed
    stop_reason = "all_gates_passed" if all_gates_passed else "max_trials_exceeded" if max_trials_exceeded else None
    return {
        "n_trials": n_trials,
        "max_trials_without_pass": MAX_TRIALS_WITHOUT_PASS,
        "dsr": dsr,
        "dsr_min": DSR_MIN,
        "pbo_gate_max": PBO_GATE_MAX,
        "two_tick_stress_pass": stress_pass,
        "all_gates_passed": all_gates_passed,
        "max_trials_exceeded": max_trials_exceeded,
        "stop_spawning": stop_reason is not None,
        "stop_reason": stop_reason,
    }


def evidence_state(root: Path, refs: list[str]) -> dict[str, Any]:
    ledger_path = root / "EXPERIMENTS.jsonl"
    current_text = ledger_path.read_text(encoding="utf-8") if ledger_path.exists() else ""
    rows = jsonl_rows(current_text)
    ref_rows: dict[str, dict[str, dict[str, Any]]] = {}
    for ref in refs:
        ledger_text = git_output(root, "show", f"{ref}:EXPERIMENTS.jsonl")
        if ledger_text is None:
            continue
        parsed = jsonl_rows(ledger_text)
        ref_rows[ref] = parsed
        rows.update(parsed)
    return {
        "refs": refs,
        "rows": rows,
        "ref_rows": ref_rows,
        "current_rows": jsonl_rows(current_text),
        "n_trials": sum(1 for row in rows.values() if isinstance(row.get("metrics"), dict)),
    }


def append_missing_evidence_rows(root: Path, evidence: Mapping[str, Any]) -> int:
    missing = [row for row_id, row in evidence["rows"].items() if row_id not in evidence["current_rows"]]
    if not missing:
        return 0
    path = root / "EXPERIMENTS.jsonl"
    with path.open("a", encoding="utf-8", newline="\n") as handle:
        for row in missing:
            handle.write(json.dumps(row, sort_keys=True) + "\n")
    return len(missing)


def git_file_bytes(root: Path, ref: str, path: str) -> bytes | None:
    proc = subprocess.run(["git", "show", f"{ref}:{path}"], cwd=root, capture_output=True)
    return proc.stdout if proc.returncode == 0 else None


def restore_evidence_audit_files(root: Path, refs: list[str]) -> int:
    restored = 0
    prefix = "04_nautilus_exec/artifacts/risk_audits"
    for ref in refs:
        listing = git_output(root, "ls-tree", "-r", "--name-only", ref, "--", prefix)
        if not listing:
            continue
        for rel in [line for line in listing.splitlines() if line.endswith(".jsonl")]:
            target = root / rel
            if target.exists():
                continue
            content = git_file_bytes(root, ref, rel)
            if content is None:
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
            restored += 1
    return restored


def push_evidence_branch(root: Path, initial_tip: str | None, result: dict[str, Any]) -> None:
    def push_with_tip(tip: str | None) -> None:
        if tip:
            lease = f"--force-with-lease=refs/heads/{EVIDENCE_BRANCH}:{tip}"
            git(root, "push", lease, "origin", f"HEAD:refs/heads/{EVIDENCE_BRANCH}")
        else:
            git(root, "push", "origin", f"HEAD:refs/heads/{EVIDENCE_BRANCH}")

    try:
        push_with_tip(initial_tip)
        return
    except RuntimeError:
        pass

    refs = evidence_refs(root)
    latest = evidence_state(root, refs)
    appended = append_missing_evidence_rows(root, latest)
    restored = restore_evidence_audit_files(root, refs)
    if appended or restored:
        add_args = ["add", "EXPERIMENTS.jsonl"]
        if (root / "04_nautilus_exec/artifacts/risk_audits").exists():
            add_args.append("04_nautilus_exec/artifacts/risk_audits")
        git(root, *add_args)
        git(root, "commit", "-m", "Consolidate concurrent auto-loop evidence")
        result["concurrent_evidence_rows"] = appended
        result["concurrent_evidence_audits"] = restored
        result["evidence_commit"] = git(root, "rev-parse", "HEAD").stdout.strip()
        result["commit"] = result["evidence_commit"]
    git(root, "branch", "-f", EVIDENCE_BRANCH, "HEAD")
    push_with_tip(remote_evidence_tip(root))


def restore_git_branch(root: Path, branch: str, commit: str) -> None:
    if branch:
        git(root, "switch", branch)
    else:
        git(root, "switch", "--detach", commit)


def update_state(root: Path, result: Mapping[str, Any]) -> None:
    path = root / "STATE.md"
    text = path.read_text(encoding="utf-8") if path.exists() else "# Loopagent state\n"
    section = f"""## Autonomous runner status

- Last run: `{result['run_id']}`
- Branch: `{result.get('branch', 'none')}`
- Provider: `{result['provider']}` via `{result['proposal_source']}`
- Candidate mutation: `{result['mutation_index']}`
- 2-tick gate DSR: `{result['candidate_metrics']['dsr']:.6f}`
- PBO proxy: `{result['candidate_metrics']['pbo']:.6f}`
- 2-tick stress Sharpe: `{result['candidate_metrics']['stress_sharpe']:.6f}`
- Outcome: `{result['action']}`

"""
    marker = "## Autonomous runner status\n\n"
    if marker in text:
        before, rest = text.split(marker, 1)
        next_match = re.search(r"\n## ", rest)
        suffix = rest[next_match.start() + 1 :] if next_match else ""
        text = before + section + suffix
    elif "\n## Safety constraints" in text:
        text = text.replace("\n## Safety constraints", "\n" + section + "## Safety constraints", 1)
    else:
        text = text.rstrip() + "\n\n" + section
    path.write_text(text, encoding="utf-8")


def snapshot_files(root: Path, paths: list[Path]) -> dict[Path, bytes | None]:
    snapshot: dict[Path, bytes | None] = {}
    for rel in paths:
        path = root / rel
        snapshot[rel] = path.read_bytes() if path.exists() else None
    return snapshot


def restore_snapshot_paths(root: Path, snapshot: Mapping[Path, bytes | None], paths: list[Path]) -> None:
    for rel in paths:
        path = root / rel
        content = snapshot.get(rel)
        if content is None:
            path.unlink(missing_ok=True)
        else:
            path.write_bytes(content)


def restore_snapshot(root: Path, snapshot: Mapping[Path, bytes | None], extra_files: list[Path]) -> None:
    for rel, content in snapshot.items():
        path = root / rel
        if content is None:
            path.unlink(missing_ok=True)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
    for rel in extra_files:
        (root / rel).unlink(missing_ok=True)


def merge_pr(root: Path, pr_url: str, head_commit: str) -> str:
    number = pr_url.rstrip("/").rsplit("/", 1)[-1]
    if not number.isdigit():
        raise RuntimeError(f"could not parse PR number from {pr_url}")
    proc = run_command(["gh", "pr", "merge", number, "--squash", "--match-head-commit", head_commit], root)
    if proc.returncode != 0:
        raise RuntimeError(f"gh pr merge failed: {proc.stderr or proc.stdout}")
    return number


def open_pr(root: Path, branch: str, result: Mapping[str, Any]) -> str:
    body = (
        "Autonomous Loopagent candidate improvement.\n\n"
        f"- Run: `{result['run_id']}`\n"
        f"- Provider: `{result['provider']}` / `{result['proposal_source']}`\n"
        f"- DSR: `{result['candidate_metrics']['dsr']:.6f}`\n"
        f"- PBO: `{result['candidate_metrics']['pbo']:.6f}`\n"
        f"- 2-tick stress Sharpe: `{result['candidate_metrics']['stress_sharpe']:.6f}`\n"
    )
    proc = run_command(
        [
            "gh",
            "pr",
            "create",
            "--base",
            "main",
            "--head",
            branch,
            "--title",
            f"Auto-loop candidate {result['run_id']}",
            "--body",
            body,
        ],
        root,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"gh pr create failed: {proc.stderr or proc.stdout}")
    return proc.stdout.strip().splitlines()[-1]


def run_once(
    root: Path,
    execute: bool = False,
    push: bool = False,
    create_pr: bool = False,
    rows: int = 120,
    seed: int = 734,
    provider: str | None = None,
    dead_bands: tuple[float, ...] = (0.0, 0.03, 0.06),
) -> dict[str, Any]:
    root = root.resolve()
    provider_name = provider or os.environ.get("LLM_PROVIDER") or "rule_based"
    if provider_name not in PROVIDERS:
        raise ValueError(f"LLM_PROVIDER must be one of {sorted(PROVIDERS)}")
    metrics = load_metrics(root)
    refs = evidence_refs(root)
    evidence_lease_tip = remote_evidence_tip(root)
    evidence = evidence_state(root, refs)
    gate_status = hard_stop_status(metrics, int(evidence["n_trials"]))
    if gate_status["stop_spawning"]:
        return {"action": "skipped", "reason": gate_status["stop_reason"], "status": gate_status}
    if not paper_only_verified(root):
        raise RuntimeError("PAPER_ONLY = True is not verified")

    proposal, original_text = propose(root, provider_name, os.environ, int(gate_status["n_trials"]))
    base_result: dict[str, Any] = {
        "action": "dry_run",
        "provider": provider_name,
        "proposal_source": proposal.source,
        "provider_error": proposal.provider_error,
        "params": proposal.params,
        "hard_stop": gate_status,
    }
    if not execute:
        return base_result

    if not git_clean(root):
        raise RuntimeError("working tree has tracked uncommitted changes; refusing autonomous mutation")
    original_branch = git(root, "branch", "--show-current").stdout.strip()
    original_commit = git(root, "rev-parse", "HEAD").stdout.strip()
    run_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    branch = f"auto-loop/run-{run_id}"
    target = root / TARGET_REL
    result: dict[str, Any] = {
        **base_result,
        "action": "discarded",
        "run_id": run_id,
        "branch": branch,
        "mutation_index": proposal.params["mutation_index"],
        "evidence_refs": refs,
    }

    audit_dir = root / "04_nautilus_exec/artifacts/risk_audits"
    preexisting_audits: set[Path] = set()
    watched = [
        TARGET_REL,
        Path("EXPERIMENTS.jsonl"),
        Path("STATE.md"),
        Path("04_nautilus_exec/execution_stress_report.json"),
        Path("04_nautilus_exec/REPORT.md"),
    ]
    snapshot: dict[Path, bytes | None] = {}
    branch_created = False
    try:
        git(root, "switch", "-c", branch, original_commit)
        branch_created = True
        preexisting_audits = set(audit_dir.glob("*.jsonl")) if audit_dir.exists() else set()
        snapshot = snapshot_files(root, watched)
        result["imported_evidence_rows"] = append_missing_evidence_rows(root, evidence)
        result["restored_evidence_audits"] = restore_evidence_audit_files(root, refs)
        target.write_text(replace_block(original_text, proposal.block), encoding="utf-8")

        leakage = run_command([sys.executable, "-m", "pytest", "-q", "tests/test_no_leakage.py"], root, timeout=180)
        result["leakage_audit"] = asdict(leakage)
        if leakage.returncode != 0:
            result["action"] = "discarded"
            result["discard_reason"] = "hostile_audit_failed"
            return result

        baseline_path = root / "04_nautilus_exec/execution_stress_report.json"
        baseline_report = json.loads(baseline_path.read_text(encoding="utf-8")) if baseline_path.exists() else {}
        result["baseline_metrics"] = report_gate_metrics(baseline_report)

        candidate_report = evaluate_candidate(root, proposal.params, rows=rows, seed=seed, dead_bands=dead_bands)
        result["candidate_metrics"] = report_gate_metrics(candidate_report)
        improved = candidate_improved(baseline_report, candidate_report)
        result["improved"] = improved
        full_tests = run_command([sys.executable, "-m", "pytest", "-q"], root, timeout=240)
        result["full_tests"] = asdict(full_tests)
        tests_passed = full_tests.returncode == 0
        result["verification_passed"] = tests_passed
        if improved and tests_passed:
            result["action"] = "winner"
        else:
            result["action"] = "discarded"
            result["discard_reason"] = "full_tests_failed" if not tests_passed else "candidate_not_improved"
        update_state(root, result)
        round_status = {
            "experiment_id": f"auto-loop-{run_id}-round-status",
            "event": "round_status",
            "timestamp": datetime.now(UTC).isoformat(),
            "run_id": run_id,
            "status": result["action"],
            "reason": result.get("discard_reason"),
            "provider": provider_name,
            "proposal_source": proposal.source,
            "params": proposal.params,
        }
        with (root / "EXPERIMENTS.jsonl").open("a", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps(round_status, sort_keys=True) + "\n")
        final_ledger = run_command([sys.executable, "orchestrator/verify_experiments.py", "EXPERIMENTS.jsonl"], root, timeout=60)
        result["ledger_verification"] = asdict(final_ledger)
        if final_ledger.returncode != 0:
            result["action"] = "discarded"
            result["discard_reason"] = "experiment_ledger_invalid"
            return result

        candidate_paths = [TARGET_REL, Path("04_nautilus_exec/execution_stress_report.json"), Path("04_nautilus_exec/REPORT.md")]
        candidate_contents = {rel: (root / rel).read_bytes() for rel in candidate_paths}
        restore_snapshot_paths(root, snapshot, candidate_paths)

        git(root, "add", "EXPERIMENTS.jsonl", "STATE.md", "04_nautilus_exec/artifacts/risk_audits")
        git(root, "commit", "-m", f"Record auto-loop evidence {run_id}")
        evidence_commit = git(root, "rev-parse", "HEAD").stdout.strip()
        result["evidence_commit"] = evidence_commit
        result["commit"] = evidence_commit
        result["evidence_committed"] = True
        git(root, "branch", "-f", EVIDENCE_BRANCH, "HEAD")
        if push:
            push_evidence_branch(root, evidence_lease_tip, result)

        if improved and tests_passed:
            for rel, content in candidate_contents.items():
                (root / rel).write_bytes(content)
            git(root, "add", str(TARGET_REL), "04_nautilus_exec/execution_stress_report.json", "04_nautilus_exec/REPORT.md")
            git(root, "commit", "-m", f"Auto-loop candidate {run_id}")
            result["commit"] = git(root, "rev-parse", "HEAD").stdout.strip()

        if push:
            git(root, "push", "-u", "origin", branch)
            result["pushed"] = True
        if create_pr and result["action"] == "winner":
            result["pr_url"] = open_pr(root, branch, result)
            if os.environ.get("ENABLE_AUTO_MERGE") == "true" and os.environ.get("GITHUB_ACTIONS") == "true":
                result["merged_pr"] = merge_pr(root, str(result["pr_url"]), str(result["commit"]))
        return result
    finally:
        committed = "commit" in result
        if not committed and snapshot:
            current_audits = set(audit_dir.glob("*.jsonl")) if audit_dir.exists() else set()
            extra = [path.relative_to(root) for path in current_audits - preexisting_audits]
            restore_snapshot(root, snapshot, extra)
        restore_git_branch(root, original_branch, original_commit)
        if branch_created and not committed:
            git(root, "branch", "-D", branch, check=False)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run one Devin-free autonomous Loopagent mutation/evaluation cycle.")
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--execute", action="store_true", help="Mutate/evaluate; default only prints the proposed mutation.")
    parser.add_argument("--push", action="store_true", help="Push the auto-loop evidence/candidate branch.")
    parser.add_argument("--open-pr", action="store_true", help="Open a PR for a pushed winning branch with gh.")
    parser.add_argument("--rows", type=int, default=120)
    parser.add_argument("--seed", type=int, default=734)
    parser.add_argument("--provider", choices=sorted(PROVIDERS))
    args = parser.parse_args(argv)
    result = run_once(
        args.root,
        execute=args.execute,
        push=args.push,
        create_pr=args.open_pr,
        rows=args.rows,
        seed=args.seed,
        provider=args.provider,
    )
    print(json.dumps(result, indent=2, sort_keys=True, default=str))
    return 0 if result.get("action") in {"dry_run", "discarded", "winner", "skipped"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
