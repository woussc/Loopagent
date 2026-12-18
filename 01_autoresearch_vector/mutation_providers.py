"""Headless mutation-provider routing for the autoresearch loop.

`none` is fully programmatic. Hosted providers are optional JSON proposal
channels; every response is clamped back into the same low-degree structural
search space, so providers cannot widen the degrees of freedom or bypass audits.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request

import mutation_engine

PROVIDERS = ("gemini", "openai", "anthropic", "ollama", "none")


def _post_json(url: str, payload: dict, headers: dict[str, str] | None = None, timeout: int = 60) -> dict:
    body = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(url, data=body, method="POST")
    request.add_header("Content-Type", "application/json")
    for key, value in (headers or {}).items():
        request.add_header(key, value)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:300]
        raise RuntimeError(f"mutation provider HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"mutation provider connection failed: {exc.reason}") from exc


def _prompt(trial_index: int, prior_rows: list[dict]) -> str:
    structural = [r for r in prior_rows if r.get("structure") in mutation_engine.STRUCTURAL_ARCHETYPES]
    recent = structural[-5:]
    recent_summary = [
        {
            "experiment_id": r.get("experiment_id"),
            "structure": r.get("structure"),
            "Val_Sharpe": r.get("Val_Sharpe"),
            "keep_or_discard": r.get("keep_or_discard"),
            "failure_reason": str(r.get("failure_reason", ""))[:160],
        }
        for r in recent
    ]
    specs = {
        name: {
            "label": spec["label"],
            "default_params": spec["params"],
            "int_ranges": spec["int_ranges"],
            "float_ranges": spec["float_ranges"],
        }
        for name, spec in mutation_engine.STRUCTURAL_ARCHETYPES.items()
    }
    structures = ", ".join(list(mutation_engine.STRUCTURAL_ARCHETYPES.keys()))
    return (
        "Propose exactly one low-degree-of-freedom quantitative strategy mutation. "
        "Return only JSON with keys structure, params, hypothesis. "
        f"Choose structure from {structures} and keep params inside the supplied ranges. "
        "Avoid high-frequency, AVWAP, intraday, or highly parameterized overlays. "
        "Candidates must achieve in-sample Sharpe >= 0.70 across 2015-2022 (including 2020 and 2022 crises) and beat incumbent Validation Sharpe. "
        "Prefer vuca_tsmom_parity or trend_canary over unhedged monthly_parity when IS_Sharpe < 0.70. "
        f"Trial index: {trial_index}. Structural templates: {json.dumps(specs, sort_keys=True)}. "
        f"Recent structural outcomes: {json.dumps(recent_summary, sort_keys=True)}"
    )


def _extract_json(text: str) -> dict:
    match = re.search(r"\{.*\}", text, flags=re.DOTALL)
    if not match:
        raise RuntimeError("mutation provider returned no JSON object")
    try:
        return json.loads(match.group(0))
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"mutation provider returned invalid JSON: {exc}") from exc


def _call_openai(prompt: str) -> str:
    key = os.environ.get("OPENAI_API_KEY")
    if not key:
        raise RuntimeError("OPENAI_API_KEY is not set")
    model = os.environ.get("LOOPAGENT_OPENAI_MODEL", "gpt-4o-mini")
    response = _post_json(
        "https://api.openai.com/v1/chat/completions",
        {"model": model, "messages": [{"role": "user", "content": prompt}], "temperature": 0.2},
        {"Authorization": f"Bearer {key}"},
    )
    return response["choices"][0]["message"]["content"]


def _call_anthropic(prompt: str) -> str:
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        raise RuntimeError("ANTHROPIC_API_KEY is not set")
    model = os.environ.get("LOOPAGENT_ANTHROPIC_MODEL", "claude-3-5-haiku-latest")
    response = _post_json(
        "https://api.anthropic.com/v1/messages",
        {"model": model, "max_tokens": 1200, "temperature": 0.2, "messages": [{"role": "user", "content": prompt}]},
        {"x-api-key": key, "anthropic-version": "2023-06-01"},
    )
    return "".join(part.get("text", "") for part in response.get("content", []))


def _call_gemini(prompt: str) -> str:
    key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not key:
        raise RuntimeError("GEMINI_API_KEY or GOOGLE_API_KEY is not set")
    model = os.environ.get("LOOPAGENT_GEMINI_MODEL", "gemini-4-hydrogen")
    response = _post_json(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}",
        {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"temperature": 0.2}},
    )
    return "".join(part.get("text", "") for part in response["candidates"][0]["content"]["parts"])


def _call_ollama(prompt: str) -> str:
    model = os.environ.get("LOOPAGENT_OLLAMA_MODEL", "qwen2.5-coder:7b")
    base = os.environ.get("LOOPAGENT_OLLAMA_URL", "http://127.0.0.1:11434")
    response = _post_json(f"{base.rstrip('/')}/api/generate", {"model": model, "prompt": prompt, "stream": False})
    return response.get("response", "")


def _clamp_structural_params(structure: str, params: dict) -> dict:
    spec = mutation_engine.STRUCTURAL_ARCHETYPES[structure]
    out = dict(spec["params"])
    for key in spec["int_ranges"]:
        if key in params:
            lo, hi = spec["int_ranges"][key]
            out[key] = int(max(lo, min(hi, round(float(params[key])))))
    for key in spec["float_ranges"]:
        if key in params:
            lo, hi = spec["float_ranges"][key]
            out[key] = float(max(lo, min(hi, float(params[key]))))
    return out


def assert_provider_configured(provider: str) -> None:
    """Fail fast for missing hosted-provider credentials before data loading."""
    if provider == "openai" and not os.environ.get("OPENAI_API_KEY"):
        raise RuntimeError("OPENAI_API_KEY is not set")
    if provider == "anthropic" and not os.environ.get("ANTHROPIC_API_KEY"):
        raise RuntimeError("ANTHROPIC_API_KEY is not set")
    if provider == "gemini" and not (os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")):
        raise RuntimeError("GEMINI_API_KEY or GOOGLE_API_KEY is not set")


def propose_with_provider(provider: str, trial_index: int, prior_rows: list[dict] | None = None, seed: int = 0) -> dict:
    if provider not in PROVIDERS:
        raise ValueError(f"unsupported llm provider {provider}")
    if provider == "none":
        return mutation_engine.propose_structural_candidate(trial_index, prior_rows, seed=seed)

    prompt = _prompt(trial_index, prior_rows or [])
    if provider == "openai":
        text = _call_openai(prompt)
    elif provider == "anthropic":
        text = _call_anthropic(prompt)
    elif provider == "gemini":
        text = _call_gemini(prompt)
    else:
        text = _call_ollama(prompt)

    payload = _extract_json(text)
    structure = str(payload.get("structure", ""))
    if structure not in mutation_engine.STRUCTURAL_ARCHETYPES:
        raise RuntimeError(f"mutation provider chose invalid structure {structure!r}")
    if not isinstance(payload.get("params"), dict):
        raise RuntimeError("mutation provider JSON missing object field 'params'")
    params = _clamp_structural_params(structure, payload["params"])
    hypothesis = str(payload.get("hypothesis") or f"{provider} structural mutation: {structure}")[:300]
    return {
        "params": params,
        "hypothesis": hypothesis,
        "structure": structure,
        "source": mutation_engine.render_structural_strategy(params, hypothesis, structure),
    }
