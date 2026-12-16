"""Autonomous Qlib/RD-Agent-style factor mining and tabular ML loop.

Architecture follows RD-Agent(Q)'s alternating loop:

    Researcher proposal -> implementation/query -> validation backtest metrics
    -> self-audit feedback -> next-round proposals.

Qlib supplies binary storage, expression evaluation, Alpha158, and portfolio
backtesting.  The machine-learning layer is deliberately CPU-tabular only
(LightGBM and Ridge); no zero-shot time-series foundation model is used.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import types
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

try:
    from evolved_factors import (
        FactorSpec,
        catalog_by_round,
        deterministic_factor_round,
        factor_catalog,
        validate_unique_names,
    )
except ImportError:  # direct execution from repository root
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from evolved_factors import (
        FactorSpec,
        catalog_by_round,
        deterministic_factor_round,
        factor_catalog,
        validate_unique_names,
    )

TRAIN_START = "2015-01-01"
TRAIN_END = "2021-12-31"
VALID_START = "2022-01-01"
VALID_END = "2024-11-30"
HOLDOUT_START = "2024-12-01"
HOLDOUT_END = "2026-12-01"
FULL_START = TRAIN_START
FULL_END = HOLDOUT_END
BURNIN_START = "2020-09-01"
LABEL_EXPR = "Ref($close, -2)/Ref($close, -1) - 1"
# The label spans the next two trading sessions.  Rows whose label window
# touches the locked holdout must be purged from validation and final fitting.
LABEL_FORWARD_SESSIONS = 2
RANDOM_SEED = 734
METHODOLOGY_VERSION = "strict_purge_terminal_v2"

MIN_ABS_RANKIC = 0.02
MIN_ICIR = 0.30
MAX_EXISTING_CORR = 0.70
MIN_COVERAGE = 0.80

ROOT = Path(__file__).resolve().parents[1]
LOOP_DIR = Path(__file__).resolve().parent
RESULTS_DIR = LOOP_DIR / "results"
SCRATCH_DIR = LOOP_DIR / "scratch"
CACHE_DIR = LOOP_DIR / "data" / "cache"
EXPERIMENTS_PATH = ROOT / "EXPERIMENTS.jsonl"
STATE_PATH = ROOT / "STATE.md"
REPORT_PATH = LOOP_DIR / "REPORT.md"
LEADERBOARD_PATH = RESULTS_DIR / "factors_leaderboard.json"
SIGNALS_PATH = RESULTS_DIR / "ml_signals_v2.parquet"
HOLDOUT_LOCK = RESULTS_DIR / "HOLDOUT_LOCK"
PRODUCTION_SPEC_PATH = RESULTS_DIR / "production_model_spec.json"
LLM_PROVIDERS = ("gemini", "openai", "anthropic", "ollama", "none")
DEFAULT_MODEL_CONFIG = {
    "ridge_alpha": 10.0,
    "n_estimators": 600,
    "learning_rate": 0.04,
    "num_leaves": 64,
    "max_depth": -1,
    "subsample": 0.85,
    "colsample_bytree": 0.75,
    "reg_lambda": 8.0,
    "min_child_samples": 80,
    "lightgbm_weight": 0.65,
    "early_stopping_rounds": 80,
}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def as_jsonable(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {str(k): as_jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [as_jsonable(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        return float(obj)
    if isinstance(obj, (np.ndarray,)):
        return obj.tolist()
    if isinstance(obj, (pd.Timestamp, datetime)):
        return obj.isoformat()
    if pd.isna(obj) if not isinstance(obj, (list, tuple, dict, np.ndarray)) else False:
        return None
    return obj


def append_experiment(event: dict) -> None:
    event = as_jsonable(event)
    event.setdefault("timestamp", utc_now())
    with EXPERIMENTS_PATH.open("a", encoding="utf-8") as f:
        f.write(json.dumps(event, sort_keys=True) + "\n")


def read_experiments() -> list[dict]:
    if not EXPERIMENTS_PATH.exists():
        return []
    rows = []
    for line in EXPERIMENTS_PATH.read_text(encoding="utf-8").splitlines():
        if line.strip():
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                pass
    return rows


def resolve_repo_path(path: str | Path) -> Path:
    """Resolve CLI paths portably: relative paths are repository-relative."""
    p = Path(path).expanduser()
    return p if p.is_absolute() else ROOT / p


def portable_path(path: str | Path) -> str:
    """Render paths in artifacts without machine-specific absolute prefixes."""
    p = Path(path)
    try:
        return p.resolve().relative_to(ROOT.resolve()).as_posix()
    except Exception:
        return p.as_posix()


def resolve_recorded_artifact_path(recorded_path: str | Path) -> Path:
    """Resolve a ledger artifact path across OSes and checkout locations.

    Relative artifact paths are repository-relative even when they happen to
    contain the loop directory name.  Machine-specific absolute paths are used
    verbatim when present; otherwise they are remapped into this checkout only
    when the corresponding in-repository artifact actually exists.
    """
    original = str(recorded_path)
    raw = original.replace("\\", "/")
    absolute_any_os = raw.startswith("/") or raw.startswith("//") or bool(re.match(r"^[A-Za-z]:/", raw))
    if not absolute_any_os:
        return resolve_repo_path(original)

    recorded = Path(original)
    if recorded.exists():
        return recorded
    marker = "02_qlib_rd_loop/"
    if marker in raw:
        candidate = LOOP_DIR / raw.split(marker, 1)[1]
        if candidate.exists():
            return candidate
    return recorded


def init_qlib(qlib_dir: Path):
    import qlib

    qlib.init(provider_uri=str(qlib_dir.resolve()), region="us", kernels=1)


def normalize_panel(df: pd.DataFrame) -> pd.DataFrame:
    """Normalize Qlib output to a sorted (datetime, instrument) MultiIndex."""
    if df.empty:
        return df
    out = df.copy()
    if list(out.index.names) == ["instrument", "datetime"]:
        out = out.swaplevel(0, 1)
    elif list(out.index.names) != ["datetime", "instrument"]:
        names = list(out.index.names)
        if "datetime" in names and "instrument" in names:
            out = out.reorder_levels(["datetime", "instrument"])
    return out.sort_index()


def fetch_expression(expression: str, start: str, end: str) -> pd.DataFrame:
    from qlib.data import D

    raw = D.features(D.instruments("all"), [expression], start_time=start, end_time=end)
    panel = normalize_panel(raw)
    if panel.empty:
        return panel
    panel.columns = ["value"]
    return panel


def fetch_expressions(expressions: list[str], names: list[str], start: str, end: str) -> pd.DataFrame:
    from qlib.data import D

    raw = D.features(D.instruments("all"), expressions, start_time=start, end_time=end)
    panel = normalize_panel(raw)
    if panel.empty:
        return panel
    panel.columns = names
    return panel


def panel_to_long(panel: pd.DataFrame, value_col: str = "value") -> pd.DataFrame:
    out = panel.reset_index()
    return out[["datetime", "instrument", value_col]].copy()


EXPRESSION_FUNCTIONS = {
    "abs": None,
    "corr": 2,
    "greater": None,
    "kurt": 1,
    "less": None,
    "log": None,
    "max": 1,
    "mean": 1,
    "min": 1,
    "quantile": 1,
    "ref": 1,
    "rsquare": 1,
    "sign": None,
    "skew": 1,
    "slope": 1,
    "std": 1,
    "sum": 1,
}
EXPRESSION_FIELDS = {"open", "high", "low", "close", "volume", "vwap", "amount", "factor"}


def _numeric_ast_value(node: ast.AST) -> float | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
        return float(node.value)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        inner = _numeric_ast_value(node.operand)
        if inner is not None:
            return inner if isinstance(node.op, ast.UAdd) else -inner
    return None


def expression_static_errors(expression: str) -> list[str]:
    """Reject non-whitelisted or forward-looking Qlib expression syntax.

    Qlib expressions are evaluator input, so LLM-generated text must be a
    restricted arithmetic AST: OHLCV fields, numeric constants, arithmetic,
    and a small set of named time-series operators only.  In particular this
    rejects nested negative ``Ref`` lags that a flat regex can miss.
    """
    errors: list[str] = []

    def add(reason: str) -> None:
        if reason not in errors:
            errors.append(reason)

    pythonish = re.sub(r"\$([A-Za-z][A-Za-z0-9_]*)", r"\1", expression)
    try:
        tree = ast.parse(pythonish, mode="eval")
    except SyntaxError:
        return ["invalid_expression_syntax"]

    def walk(node: ast.AST) -> None:
        if isinstance(node, ast.Expression):
            walk(node.body)
            return
        if isinstance(node, ast.Constant):
            if not isinstance(node.value, (int, float)) or isinstance(node.value, bool) or not np.isfinite(float(node.value)):
                add("unsafe_expression_constant")
            return
        if isinstance(node, ast.Name):
            if node.id.lower() not in EXPRESSION_FIELDS:
                add(f"unsafe_expression_name:{node.id}")
            return
        if isinstance(node, ast.BinOp):
            if not isinstance(node.op, (ast.Add, ast.Sub, ast.Mult, ast.Div)):
                add("unsafe_expression_operator")
            walk(node.left)
            walk(node.right)
            return
        if isinstance(node, ast.UnaryOp):
            if not isinstance(node.op, (ast.UAdd, ast.USub)):
                add("unsafe_expression_operator")
            walk(node.operand)
            return
        if isinstance(node, ast.Call):
            if not isinstance(node.func, ast.Name):
                add("unsafe_expression_call")
            else:
                func = node.func.id.lower()
                if func not in EXPRESSION_FUNCTIONS:
                    add(f"unsafe_expression_function:{node.func.id}")
                else:
                    window_index = EXPRESSION_FUNCTIONS[func]
                    if node.keywords:
                        add("unsafe_expression_keyword_argument")
                    if func == "ref":
                        if len(node.args) != 2:
                            add("invalid_ref_arity")
                        else:
                            lag = _numeric_ast_value(node.args[1])
                            if lag is None or not float(lag).is_integer():
                                add("invalid_ref_lag")
                            elif lag < 0:
                                add("future_reference_negative_lag")
                    elif window_index is not None and len(node.args) > window_index:
                        window = _numeric_ast_value(node.args[window_index])
                        if window is None or not float(window).is_integer() or window <= 0:
                            add(f"invalid_{func}_window")
            for arg in node.args:
                walk(arg)
            for keyword in node.keywords:
                walk(keyword.value)
            return
        add(f"unsafe_expression_node:{type(node).__name__}")

    walk(tree)
    return errors


def leakage_scan(expression: str) -> list[str]:
    reasons = expression_static_errors(expression)
    if re.search(r"Ref\s*\(\s*[^,]+,\s*-\s*\d+", expression, flags=re.IGNORECASE):
        reasons.append("future_reference_negative_lag")
    banned = ["ffill", "forward_fill", "fillna", "shift(-", "future"]
    lowered = expression.lower().replace(" ", "")
    for token in banned:
        if token in lowered:
            reasons.append(f"forbidden_leakage_token:{token}")
    return list(dict.fromkeys(reasons))


def daily_rank_ic(frame: pd.DataFrame, value_col: str, label_col: str = "label") -> pd.Series:
    """Vectorized per-date Spearman correlation; equivalent to grouped rank correlations."""
    use = frame[["datetime", value_col, label_col]].dropna().copy()
    if use.empty:
        return pd.Series(dtype=float)
    grouped = use.groupby("datetime", sort=True)
    use["_vr"] = grouped[value_col].rank()
    use["_yr"] = grouped[label_col].rank()
    grouped = use.groupby("datetime", sort=True)
    use["_vr"] = use["_vr"] - grouped["_vr"].transform("mean")
    use["_yr"] = use["_yr"] - grouped["_yr"].transform("mean")
    use["_num"] = use["_vr"] * use["_yr"]
    use["_vv"] = use["_vr"] * use["_vr"]
    use["_yy"] = use["_yr"] * use["_yr"]
    stats = use.groupby("datetime", sort=True)[["_num", "_vv", "_yy"]].sum()
    denom = np.sqrt(stats["_vv"] * stats["_yy"])
    out = stats["_num"] / denom.replace(0, np.nan)
    counts = use.groupby("datetime").size()
    out[counts < 10] = np.nan
    return out.dropna()


def rank_ic_metrics(pred: pd.Series, labels: pd.Series) -> dict:
    pred = pred.rename("value")
    labels = labels.rename("label")
    joined = pd.concat([pred, labels], axis=1, join="inner").dropna().reset_index()
    if joined.empty:
        return {"rank_ic": np.nan, "icir": np.nan, "ic_mean_daily": np.nan, "obs": 0}
    ics = daily_rank_ic(joined, "value", "label")
    std = float(ics.std(ddof=1)) if len(ics) > 1 else np.nan
    mean = float(ics.mean()) if len(ics) else np.nan
    return {
        "rank_ic": mean,
        "ic_mean_daily": mean,
        "icir": float(mean / std) if std and np.isfinite(std) and std > 0 else np.nan,
        "icir_annualized": float(mean / std * np.sqrt(252)) if std and np.isfinite(std) and std > 0 else np.nan,
        "ic_days": int(len(ics)),
        "obs": int(len(joined)),
    }


def evaluate_candidate_worker(payload: dict) -> dict:
    """Coder/Tester worker: materialize one Qlib expression and score validation."""
    started = time.time()
    spec = payload["spec"]
    qlib_dir = Path(payload["qlib_dir"])
    scratch_dir = Path(payload["scratch_dir"])
    result = {
        "factor": spec,
        "round": spec["round_hint"],
        "agent": "coder_tester_worker",
        "started_at": utc_now(),
        "status": "error",
        "rejection_reasons": [],
    }
    try:
        static_reasons = leakage_scan(spec["expression"])
        if static_reasons:
            result["status"] = "rejected"
            result["rejection_reasons"] = static_reasons
            result["error"] = "static leakage audit failed"
            return result

        init_qlib(qlib_dir)
        factor = fetch_expression(spec["expression"], BURNIN_START, VALID_END)
        label = fetch_expression(LABEL_EXPR, BURNIN_START, VALID_END)
        if factor.empty or label.empty:
            raise ValueError("empty factor or label panel")

        purged_end = strict_validation_end()
        f = panel_to_long(factor, "value")
        y = panel_to_long(label, "value").rename(columns={"value": "label"})
        f = f[(f["datetime"] >= VALID_START) & (f["datetime"] <= purged_end)]
        y = y[(y["datetime"] >= VALID_START) & (y["datetime"] <= purged_end)]
        merged = f.merge(y, on=["datetime", "instrument"], how="inner")
        total_rows = int(len(merged))
        nan_rows = int(merged[["value", "label"]].isna().any(axis=1).sum())
        merged = merged.replace([np.inf, -np.inf], np.nan).dropna(subset=["value", "label"])
        if merged.empty:
            raise ValueError("no finite validation observations")

        coverage = float(len(merged) / total_rows) if total_rows else 0.0
        ics = daily_rank_ic(merged, "value", "label")
        ic_mean = float(ics.mean()) if len(ics) else np.nan
        ic_std = float(ics.std(ddof=1)) if len(ics) > 1 else np.nan
        icir = float(ic_mean / ic_std) if ic_std and np.isfinite(ic_std) and ic_std > 0 else np.nan

        wide = merged.pivot(index="datetime", columns="instrument", values="value").sort_index()
        ranks = wide.rank(axis=1, pct=True)
        turnover = float(ranks.diff().abs().mean(axis=1).mean())

        scratch_dir.mkdir(parents=True, exist_ok=True)
        scratch_path = scratch_dir / f"{spec['name']}.parquet"
        merged[["datetime", "instrument", "value"]].to_parquet(scratch_path, index=False)

        result.update(
            {
                "status": "tested",
                "metrics": {
                    "rank_ic": ic_mean,
                    "abs_rank_ic": abs(ic_mean) if np.isfinite(ic_mean) else np.nan,
                    "icir": icir,
                    "icir_oriented": float(abs(ic_mean) / ic_std) if ic_std and np.isfinite(ic_std) and ic_std > 0 else np.nan,
                    "icir_annualized": float(icir * np.sqrt(252)) if np.isfinite(icir) else np.nan,
                    "ic_std": ic_std,
                    "ic_days": int(len(ics)),
                    "turnover": turnover,
                    "coverage": coverage,
                    "nan_rows_dropped": nan_rows,
                    "observations": int(len(merged)),
                },
                "scratch_path": str(scratch_path),
                "runtime_seconds": round(time.time() - started, 3),
            }
        )
    except Exception as exc:
        result["error"] = str(exc)
        result["rejection_reasons"] = ["execution_error"]
        result["runtime_seconds"] = round(time.time() - started, 3)
    return as_jsonable(result)


def _post_json(url: str, payload: dict, headers: dict[str, str] | None = None, timeout: int = 45) -> dict:
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", **(headers or {})},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def _llm_prompt(round_idx: int, count: int, prior_trials: list[dict]) -> str:
    family_feedback = ResearcherAgent.family_feedback(prior_trials) if prior_trials else {}
    return (
        "Propose exactly "
        f"{count} novel cross-sectional equity/ETF factors for autonomous round {round_idx}. "
        "Return only a JSON array; no markdown or prose. Each object must have keys "
        "name, expression, hypothesis, family, source. Qlib expressions may use only current or positive-lagged "
        "$open, $high, $low, $close, $volume, $vwap and operators such as Ref(x,positive_lag), Mean, Std, Sum, "
        "Max, Min, Corr, Slope, Rsquare, Abs, Log, Sign, Greater. Never use negative Ref lags, fillna, or future data. "
        "Names must be snake_case and unique. Prefer hypotheses distinct from recently weak families. "
        f"Measured absolute ICIR by family from prior trials: {json.dumps(family_feedback, sort_keys=True)}."
    )


def _extract_json_array(text: str) -> list[dict]:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    start, end = cleaned.find("["), cleaned.rfind("]")
    if start < 0 or end <= start:
        raise ValueError("LLM response did not contain a JSON array")
    parsed = json.loads(cleaned[start : end + 1])
    if not isinstance(parsed, list):
        raise ValueError("LLM response JSON was not an array")
    return parsed


def _provider_completion(provider: str, prompt: str) -> str:
    if provider == "openai":
        key = os.environ.get("OPENAI_API_KEY")
        if not key:
            raise RuntimeError("OPENAI_API_KEY is not set")
        model = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
        data = _post_json(
            os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/") + "/chat/completions",
            {"model": model, "messages": [{"role": "user", "content": prompt}], "temperature": 0.2},
            {"Authorization": f"Bearer {key}"},
        )
        return data["choices"][0]["message"]["content"]
    if provider == "anthropic":
        key = os.environ.get("ANTHROPIC_API_KEY")
        if not key:
            raise RuntimeError("ANTHROPIC_API_KEY is not set")
        model = os.environ.get("ANTHROPIC_MODEL", "claude-3-5-haiku-latest")
        data = _post_json(
            "https://api.anthropic.com/v1/messages",
            {"model": model, "max_tokens": 4096, "temperature": 0.2, "messages": [{"role": "user", "content": prompt}]},
            {"x-api-key": key, "anthropic-version": "2023-06-01"},
        )
        return "".join(block.get("text", "") for block in data.get("content", []))
    if provider == "gemini":
        key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
        if not key:
            raise RuntimeError("GEMINI_API_KEY or GOOGLE_API_KEY is not set")
        model = os.environ.get("GEMINI_MODEL", "gemini-1.5-flash")
        data = _post_json(
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"temperature": 0.2}},
            {"x-goog-api-key": key},
        )
        parts = data.get("candidates", [{}])[0].get("content", {}).get("parts", [])
        return "".join(part.get("text", "") for part in parts)
    if provider == "ollama":
        host = os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434").rstrip("/")
        model = os.environ.get("OLLAMA_MODEL", "llama3.1:8b")
        data = _post_json(
            host + "/api/generate",
            {"model": model, "prompt": prompt, "stream": False, "format": "json", "options": {"temperature": 0.2}},
            timeout=120,
        )
        return data.get("response", "")
    raise ValueError(f"unsupported LLM provider: {provider}")


def llm_factor_proposals(provider: str, round_idx: int, prior_trials: list[dict], count: int = 10) -> list[FactorSpec]:
    text = _provider_completion(provider, _llm_prompt(round_idx, count, prior_trials))
    rows = _extract_json_array(text)
    if len(rows) != count:
        raise ValueError(f"LLM returned {len(rows)} proposals, expected {count}")
    specs: list[FactorSpec] = []
    names: set[str] = set()
    prior_names = {
        str((trial.get("factor") or {}).get("name"))
        for trial in prior_trials
        if (trial.get("factor") or {}).get("name")
    }
    for idx, row in enumerate(rows, 1):
        if not isinstance(row, dict):
            raise ValueError("LLM proposal row is not an object")
        name = re.sub(r"[^a-z0-9_]+", "_", str(row.get("name", "")).lower()).strip("_")
        expression = str(row.get("expression", "")).strip()
        hypothesis = str(row.get("hypothesis", "")).strip()
        family = str(row.get("family", "llm_generated")).strip() or "llm_generated"
        if not name or not expression or not hypothesis:
            raise ValueError("LLM proposal missing name, expression, or hypothesis")
        if leakage_scan(expression):
            raise ValueError(f"LLM proposal {name} failed static leakage scan")
        if name in names or name in prior_names:
            base_name = name
            suffix = 1
            name = f"{base_name}_r{round_idx}_{idx}"
            while name in names or name in prior_names:
                suffix += 1
                name = f"{base_name}_r{round_idx}_{idx}_{suffix}"
        names.add(name)
        specs.append(
            FactorSpec(
                name=name,
                expression=expression,
                hypothesis=hypothesis,
                family=family,
                source=str(row.get("source") or f"{provider} API proposal"),
                round_hint=round_idx,
            )
        )
    validate_unique_names(specs)
    return specs


class ResearcherAgent:
    """Information-seeking proposal agent backed by literature, LLMs, or deterministic mutation.

    Provider ``none`` is fully offline and uses deterministic programmatic
    expression mutations.  Hosted or local LLM providers are optional; provider
    failures fall back to the deterministic generator with explicit provenance.
    """

    QUERIES = [
        "cross-sectional stock return factors volume price",
        "realized skewness asset pricing returns",
        "Amihud illiquidity momentum reversal",
        "overnight intraday returns stock market",
    ]

    def __init__(self, results_dir: Path, llm_provider: str = "none"):
        self.results_dir = results_dir
        self.notes_path = results_dir / "research_notes.json"
        self.rounds = catalog_by_round()
        self.llm_provider = llm_provider

    def seek_publications(self) -> list[dict]:
        if self.notes_path.exists():
            try:
                return json.loads(self.notes_path.read_text(encoding="utf-8"))
            except Exception:
                pass
        notes = []
        for query in self.QUERIES:
            entry = {"query": query, "status": "not_attempted", "results": []}
            try:
                params = urllib.parse.urlencode({"search_query": f"all:{query}", "start": 0, "max_results": 3})
                url = "https://export.arxiv.org/api/query?" + params
                try:
                    import certifi
                    import ssl

                    context = ssl.create_default_context(cafile=certifi.where())
                except Exception:
                    context = None
                with urllib.request.urlopen(url, timeout=8, context=context) as resp:
                    root = ET.fromstring(resp.read())
                ns = {"a": "http://www.w3.org/2005/Atom"}
                papers = []
                for item in root.findall("a:entry", ns):
                    title = " ".join((item.findtext("a:title", default="", namespaces=ns) or "").split())
                    link = item.findtext("a:id", default="", namespaces=ns)
                    published = item.findtext("a:published", default="", namespaces=ns)
                    if title:
                        papers.append({"title": title, "url": link, "published": published})
                entry.update({"status": "ok", "results": papers})
            except Exception as exc:
                entry.update({"status": "unavailable", "error": str(exc)})
            notes.append(entry)
        self.results_dir.mkdir(parents=True, exist_ok=True)
        self.notes_path.write_text(json.dumps(notes, indent=2), encoding="utf-8")
        return notes

    @staticmethod
    def family_feedback(trials: list[dict]) -> dict:
        scores: dict[str, list[float]] = {}
        for trial in trials:
            metrics = trial.get("metrics") or {}
            score = metrics.get("icir")
            family = (trial.get("factor") or {}).get("family")
            if family and score is not None and np.isfinite(score):
                scores.setdefault(family, []).append(abs(float(score)))
        return {family: float(np.mean(vals)) for family, vals in scores.items()}

    def propose(self, round_idx: int, prior_trials: list[dict]) -> tuple[list[FactorSpec], dict]:
        feedback = self.family_feedback(prior_trials)
        fallback_reason = None
        if self.llm_provider == "none":
            proposals = deterministic_factor_round(round_idx)
            proposal_source = "deterministic_programmatic_mutations"
        else:
            try:
                proposals = llm_factor_proposals(self.llm_provider, round_idx, prior_trials)
                proposal_source = f"{self.llm_provider}_api"
            except Exception as exc:
                # Headless CI must remain executable even when a hosted/local LLM
                # is unavailable.  The fallback is explicit in the round rationale
                # rather than silently changing the experiment provenance.
                fallback_reason = str(exc)
                proposals = deterministic_factor_round(round_idx)
                proposal_source = "deterministic_programmatic_mutations_fallback"
        validate_unique_names(proposals)
        rationale = {
            "round": round_idx,
            "llm_provider_requested": self.llm_provider,
            "proposal_source": proposal_source,
            "fallback_reason": fallback_reason,
            "family_feedback": feedback,
            "proposal_policy": (
                "Provider 'none' uses deterministic programmatic expression mutations at zero LLM cost; "
                "API provider failures fall back to the same deterministic generator and are logged."
            ),
        }
        return proposals, rationale


def max_existing_correlation(candidate_path: Path, kept: list[dict]) -> tuple[float, str | None]:
    if not kept or not str(candidate_path) or not candidate_path.is_file():
        return 0.0, None
    cand = pd.read_parquet(candidate_path).rename(columns={"value": "candidate"})
    max_corr = 0.0
    max_name = None
    for row in kept:
        path = Path(row["scratch_path"])
        if not path.exists():
            continue
        other = pd.read_parquet(path).rename(columns={"value": "existing"})
        merged = cand.merge(other, on=["datetime", "instrument"], how="inner").replace([np.inf, -np.inf], np.nan).dropna()
        if len(merged) < 100:
            continue
        corr = float(merged["candidate"].corr(merged["existing"], method="spearman"))
        if np.isfinite(corr) and abs(corr) > max_corr:
            max_corr = abs(corr)
            max_name = row["factor"]["name"]
    return max_corr, max_name


def self_audit(result: dict, kept: list[dict]) -> dict:
    """Reject weak, redundant, leaky, or poorly covered candidates."""
    audited = dict(result)
    reasons = list(result.get("rejection_reasons") or [])
    metrics = result.get("metrics") or {}
    if result.get("status") == "error":
        reasons.append("execution_error")
    rank_ic = metrics.get("rank_ic", np.nan)
    icir = metrics.get("icir_oriented", metrics.get("icir", np.nan))
    coverage = metrics.get("coverage", 0.0)
    if not np.isfinite(rank_ic) or abs(rank_ic) <= MIN_ABS_RANKIC:
        reasons.append(f"abs_rank_ic<={MIN_ABS_RANKIC}")
    if not np.isfinite(icir) or icir <= MIN_ICIR:
        reasons.append(f"icir<={MIN_ICIR}")
    if coverage < MIN_COVERAGE:
        reasons.append(f"coverage<{MIN_COVERAGE}")

    corr, corr_with = max_existing_correlation(Path(result.get("scratch_path", "")), kept)
    metrics["max_existing_corr"] = corr
    metrics["max_existing_corr_with"] = corr_with
    if corr >= MAX_EXISTING_CORR:
        reasons.append(f"corr>={MAX_EXISTING_CORR}:{corr_with}")

    # Unique while preserving order.
    reasons = list(dict.fromkeys(reasons))
    audited["metrics"] = metrics
    audited["rejection_reasons"] = reasons
    audited["status"] = "rejected" if reasons else "kept"
    audited["audit_agent"] = "self_audit"
    audited["audited_at"] = utc_now()
    return as_jsonable(audited)


def flatten_alpha158(df: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    if isinstance(df.columns, pd.MultiIndex):
        out = df.copy()
        out.columns = [c[1] if isinstance(c, tuple) and len(c) > 1 else str(c) for c in out.columns]
    else:
        out = df.copy()
    feature_cols = [c for c in out.columns if c != "LABEL0"]
    out = out.drop(columns=["LABEL0"], errors="ignore")
    return out, feature_cols


def alpha158_cache_path(qlib_dir: Path) -> Path:
    digest = hashlib.sha256()
    digest.update(str(qlib_dir.resolve()).encode("utf-8"))
    for rel in [Path("calendars") / "day.txt", Path("instruments") / "all.txt"]:
        path = qlib_dir / rel
        digest.update(str(rel).encode("utf-8"))
        digest.update(path.read_bytes() if path.exists() else b"missing")
    features_dir = qlib_dir / "features"
    for path in sorted(features_dir.glob("*/*.day.bin")) if features_dir.exists() else []:
        stat = path.stat()
        digest.update(str(path.relative_to(qlib_dir)).encode("utf-8"))
        digest.update(str((stat.st_size, stat.st_mtime_ns)).encode("ascii"))
    return CACHE_DIR / f"alpha158_{digest.hexdigest()[:16]}.pkl"


def load_alpha158(qlib_dir: Path, refresh: bool = False) -> tuple[pd.DataFrame, list[str]]:
    cache = alpha158_cache_path(qlib_dir)
    if cache.exists() and not refresh:
        df = pd.read_pickle(cache)
        return flatten_alpha158(df)

    from qlib.contrib.data.handler import Alpha158

    init_qlib(qlib_dir)
    handler = Alpha158(
        instruments="all",
        start_time=FULL_START,
        end_time=FULL_END,
        fit_start_time=TRAIN_START,
        fit_end_time=TRAIN_END,
    )
    raw = handler.fetch(col_set=["feature", "label"])
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    raw.to_pickle(cache)
    return flatten_alpha158(raw)


def fetch_forward_labels() -> pd.Series:
    label = fetch_expression(LABEL_EXPR, FULL_START, FULL_END)
    return label["value"].rename("label")


def zscore_cross_section(frame: pd.DataFrame) -> pd.DataFrame:
    x = frame.replace([np.inf, -np.inf], np.nan).astype(np.float32)
    means = x.groupby(level="datetime").transform("mean")
    stds = x.groupby(level="datetime").transform("std").replace(0, np.nan)
    z = (x - means) / stds
    return z.replace([np.inf, -np.inf], np.nan).fillna(0.0).astype(np.float32)


def split_mask(index: pd.MultiIndex, start: str, end: str) -> np.ndarray:
    dt = index.get_level_values("datetime")
    return np.asarray((dt >= pd.Timestamp(start)) & (dt <= pd.Timestamp(end)))


def strict_validation_end() -> str:
    """Last validation decision date whose two-session label ends before holdout."""
    from qlib.data import D

    calendar = [pd.Timestamp(x) for x in D.calendar(start_time=VALID_START, end_time=VALID_END)]
    pre_holdout = [x for x in calendar if x < pd.Timestamp(HOLDOUT_START)]
    if len(pre_holdout) <= LABEL_FORWARD_SESSIONS:
        raise ValueError("not enough pre-holdout calendar rows to purge validation labels")
    return str(pre_holdout[-1 - LABEL_FORWARD_SESSIONS].date())


def strict_preholdout_fit_cutoff() -> pd.Timestamp:
    """Rows on or after this date may have labels overlapping locked holdout."""
    return pd.Timestamp(strict_validation_end()) + pd.Timedelta(days=1)


def purged_training_cutoff(index: pd.MultiIndex, prediction_cutoff: pd.Timestamp) -> pd.Timestamp:
    """First decision date whose forward label can touch `prediction_cutoff`.

    A two-session label for the last one or two rows before a prediction cutoff
    still requires prices after that cutoff.  Walk-forward fitting must therefore
    embargo those rows in addition to using only earlier decision dates.
    """
    dates = pd.Index(index.get_level_values("datetime")).unique().sort_values()
    prior = dates[dates < pd.Timestamp(prediction_cutoff)]
    if len(prior) <= LABEL_FORWARD_SESSIONS:
        raise ValueError(f"not enough trading sessions before {prediction_cutoff} to purge forward labels")
    return pd.Timestamp(prior[-LABEL_FORWARD_SESSIONS])


def prepare_model_data(alpha: pd.DataFrame, feature_cols: list[str], extra: pd.DataFrame | None = None) -> dict:
    labels = fetch_forward_labels()
    data = alpha.copy()
    if extra is not None and not extra.empty:
        overlap = [c for c in extra.columns if c in data.columns]
        if overlap:
            extra = extra.drop(columns=overlap)
        data = data.join(extra, how="left")
        feature_cols = feature_cols + [c for c in extra.columns if c not in feature_cols]
    # Keep terminal feature rows even when their forward labels do not yet
    # exist.  Label-validity masks control training; inference must not lose
    # otherwise usable end-of-sample rows.
    data = data.join(labels, how="left")
    data = data.replace([np.inf, -np.inf], np.nan)

    raw_y = data["label"].astype(np.float32)
    y_mean = raw_y.groupby(level="datetime").transform("mean")
    y_std = raw_y.groupby(level="datetime").transform("std").replace(0, np.nan)
    y_z = ((raw_y - y_mean) / y_std).fillna(0.0).astype(np.float32)

    x_raw = data[feature_cols]
    x_z = zscore_cross_section(x_raw)
    idx = data.index
    label_valid = raw_y.notna().to_numpy()
    purged_valid_end = strict_validation_end()
    parts = {
        "index": idx,
        "X": x_z,
        "y_z": y_z,
        "y_raw": raw_y,
        "feature_cols": feature_cols,
        "label_valid": label_valid,
        "valid_end_requested": VALID_END,
        "valid_end_effective": purged_valid_end,
        "train": split_mask(idx, TRAIN_START, TRAIN_END) & label_valid,
        "valid": split_mask(idx, VALID_START, purged_valid_end) & label_valid,
        "holdout": split_mask(idx, HOLDOUT_START, HOLDOUT_END),
    }
    return parts


def prediction_frame(index: pd.MultiIndex, values: np.ndarray, name: str) -> pd.Series:
    return pd.Series(values, index=index, name=name)


def merged_model_config(model_config: dict | None = None) -> dict:
    return {**DEFAULT_MODEL_CONFIG, **(model_config or {})}


def fit_tabular_models(Xtr, ytr, Xv, yv, model_config: dict | None = None) -> dict:
    from sklearn.linear_model import Ridge
    import lightgbm as lgb

    cfg = merged_model_config(model_config)
    Xtr_arr = np.ascontiguousarray(np.asarray(Xtr), dtype=np.float32)
    ytr_arr = np.ascontiguousarray(np.asarray(ytr), dtype=np.float32)
    Xv_arr = np.ascontiguousarray(np.asarray(Xv), dtype=np.float32)
    yv_arr = np.ascontiguousarray(np.asarray(yv), dtype=np.float32)

    ridge = Ridge(alpha=float(cfg.get("ridge_alpha", 10.0)), random_state=RANDOM_SEED)
    ridge.fit(Xtr_arr, ytr_arr)

    gbm = lgb.LGBMRegressor(
        objective="regression",
        n_estimators=int(cfg.get("n_estimators", 600)),
        learning_rate=float(cfg.get("learning_rate", 0.04)),
        num_leaves=int(cfg.get("num_leaves", 64)),
        max_depth=int(cfg.get("max_depth", -1)),
        subsample=float(cfg.get("subsample", 0.85)),
        colsample_bytree=float(cfg.get("colsample_bytree", 0.75)),
        reg_lambda=float(cfg.get("reg_lambda", 8.0)),
        min_child_samples=int(cfg.get("min_child_samples", 80)),
        n_jobs=max(1, min(8, os.cpu_count() or 1)),
        random_state=RANDOM_SEED,
    )
    gbm.fit(
        Xtr_arr,
        ytr_arr,
        eval_set=[(Xv_arr, yv_arr)],
        eval_metric="l2",
        callbacks=[lgb.early_stopping(int(cfg.get("early_stopping_rounds", 80)), verbose=False), lgb.log_evaluation(0)],
    )
    return {"ridge": ridge, "lightgbm": gbm}


def ensemble_predictions(models: dict, X, lightgbm_weight: float = DEFAULT_MODEL_CONFIG["lightgbm_weight"]) -> pd.DataFrame:
    X_arr = np.ascontiguousarray(np.asarray(X), dtype=np.float32)
    pred = pd.DataFrame(index=np.arange(len(X_arr)))
    pred["ridge"] = models["ridge"].predict(X_arr)
    pred["lightgbm"] = models["lightgbm"].predict(X_arr)
    # Fixed weighting keeps model combination auditable; remediation variants may
    # regularize the nonlinear model's influence explicitly.
    lightgbm_weight = float(lightgbm_weight)
    pred["ensemble"] = (1.0 - lightgbm_weight) * pred["ridge"] + lightgbm_weight * pred["lightgbm"]
    return pred


def evaluate_predictions(index: pd.MultiIndex, preds: pd.DataFrame, y_raw: pd.Series, split: str, mask: np.ndarray) -> dict:
    out = {}
    split_index = index[mask]
    split_y = y_raw.iloc[np.where(mask)[0]]
    for col in preds.columns:
        series = prediction_frame(split_index, preds.loc[np.where(mask)[0], col].to_numpy(), col)
        out[col] = rank_ic_metrics(series, split_y)
    out["split"] = split
    return out


def fit_expanding_window_models(
    X: pd.DataFrame,
    y_z: pd.Series,
    index: pd.MultiIndex,
    cutoff: pd.Timestamp,
    label_valid: np.ndarray | None = None,
    model_config: dict | None = None,
) -> tuple[dict, dict]:
    """Fit Ridge/LightGBM on label-valid data strictly before cutoff."""
    dates = index.get_level_values("datetime")
    requested_cutoff = pd.Timestamp(cutoff)
    cutoff = purged_training_cutoff(index, requested_cutoff)
    eligible = np.ones(len(dates), dtype=bool) if label_valid is None else np.asarray(label_valid, dtype=bool)
    hist_pos = np.where((dates >= pd.Timestamp(TRAIN_START)) & (dates < cutoff) & eligible)[0]
    if len(hist_pos) < 1000:
        raise ValueError(f"insufficient training history before {cutoff}: {len(hist_pos)} rows")
    unique_dates = np.array(sorted(dates[hist_pos].unique()))
    tail_idx = max(1, int(len(unique_dates) * 0.85))
    tail_start = pd.Timestamp(unique_dates[min(tail_idx, len(unique_dates) - 1)])
    hist_dates = dates[hist_pos]
    core_pos = hist_pos[hist_dates < tail_start]
    tail_pos = hist_pos[hist_dates >= tail_start]
    if len(core_pos) == 0 or len(tail_pos) == 0:
        core_pos, tail_pos = hist_pos, hist_pos
    cfg = merged_model_config(model_config)
    models = fit_tabular_models(X.iloc[core_pos], y_z.iloc[core_pos], X.iloc[tail_pos], y_z.iloc[tail_pos], cfg)
    from sklearn.linear_model import Ridge

    ridge_full = Ridge(alpha=float(cfg.get("ridge_alpha", 10.0)), random_state=RANDOM_SEED)
    ridge_full.fit(
        np.ascontiguousarray(np.asarray(X.iloc[hist_pos]), dtype=np.float32),
        np.ascontiguousarray(np.asarray(y_z.iloc[hist_pos]), dtype=np.float32),
    )
    models["ridge"] = ridge_full
    meta = {
        "lightgbm_train_rows": int(len(core_pos)),
        "ridge_train_rows": int(len(hist_pos)),
        "early_stop_rows": int(len(tail_pos)),
        "history_end": str(cutoff - pd.Timedelta(days=1))[:10],
        "requested_prediction_cutoff": str(requested_cutoff.date()),
        "purged_fit_cutoff": str(cutoff.date()),
        "label_purge_sessions": LABEL_FORWARD_SESSIONS,
        "tail_start": str(tail_start)[:10],
        "lightgbm_best_iteration": int(getattr(models["lightgbm"], "best_iteration_", 0) or 0),
    }
    return models, meta


def rolling_validation_predictions(
    X: pd.DataFrame,
    y_z: pd.Series,
    index: pd.MultiIndex,
    valid_mask: np.ndarray,
    label_valid: np.ndarray | None = None,
    model_config: dict | None = None,
) -> tuple[pd.DataFrame, list[dict]]:
    """Generate validation predictions with annual expanding-origin refits using only prior data."""
    valid_pos = np.where(valid_mask)[0]
    dates = index.get_level_values("datetime")
    out = pd.DataFrame(np.nan, index=valid_pos, columns=["ridge", "lightgbm", "ensemble"], dtype=np.float32)
    fit_log = []
    cfg = merged_model_config(model_config)
    lgb_weight = float(cfg.get("lightgbm_weight", DEFAULT_MODEL_CONFIG["lightgbm_weight"]))
    for year in sorted(set(dates[valid_pos].year)):
        target_pos = valid_pos[dates[valid_pos].year == year]
        cutoff = pd.Timestamp(dates[target_pos].min())
        models, meta = fit_expanding_window_models(X, y_z, index, cutoff, label_valid=label_valid, model_config=cfg)
        fold = ensemble_predictions(models, X.iloc[target_pos], lightgbm_weight=lgb_weight)
        out.loc[target_pos, :] = fold.to_numpy(dtype=np.float32)
        meta.update({"prediction_year": int(year), "prediction_rows": int(len(target_pos))})
        fit_log.append(meta)
    return out, fit_log

def metrics_for_positional_predictions(index: pd.MultiIndex, positions: np.ndarray, preds: pd.DataFrame, y_raw: pd.Series, split: str) -> dict:
    out = {}
    split_index = index[positions]
    split_y = y_raw.iloc[positions]
    for col in ["ridge", "lightgbm", "ensemble"]:
        series = prediction_frame(split_index, preds.loc[positions, col].to_numpy(), col)
        out[col] = rank_ic_metrics(series, split_y)
    out["split"] = split
    return out


def baseline_alpha158(qlib_dir: Path) -> dict:
    started = time.time()
    alpha, feature_cols = load_alpha158(qlib_dir)
    init_qlib(qlib_dir)
    parts = prepare_model_data(alpha, feature_cols)
    X, y_z, y_raw = parts["X"], parts["y_z"], parts["y_raw"]
    tr, va = parts["train"], parts["valid"]
    Xtr, ytr = X.iloc[tr], y_z.iloc[tr]
    Xv, yv = X.iloc[va], y_z.iloc[va]
    models = fit_tabular_models(Xtr, ytr, Xv, yv)
    pred_all = ensemble_predictions(models, X)
    valid_metrics = evaluate_predictions(parts["index"], pred_all, y_raw, "validation", va)
    result = {
        "event": "alpha158_baseline",
        "session": "session-2-qlib-rd-loop",
        "methodology_version": METHODOLOGY_VERSION,
        "features": len(feature_cols),
        "train_rows": int(tr.sum()),
        "validation_rows": int(va.sum()),
        "validation_metrics": valid_metrics,
        "lightgbm_best_iteration": int(getattr(models["lightgbm"], "best_iteration_", 0) or 0),
        "runtime_seconds": round(time.time() - started, 3),
    }
    append_experiment(result)
    return result


def update_leaderboard(kept: list[dict], rounds: list[dict], extra: dict | None = None) -> dict:
    leaderboard = {
        "generated_at": utc_now(),
        "audit_thresholds": {
            "min_abs_rank_ic": MIN_ABS_RANKIC,
            "min_icir": MIN_ICIR,
            "max_existing_corr": MAX_EXISTING_CORR,
            "min_coverage": MIN_COVERAGE,
        },
        "kept_count": len(kept),
        "kept_factors": kept,
        "rounds": rounds,
    }
    if extra:
        leaderboard.update(extra)
    if LEADERBOARD_PATH.exists():
        try:
            previous = json.loads(LEADERBOARD_PATH.read_text(encoding="utf-8"))
        except Exception:
            previous = {}
        for key in ("baseline", "final_model"):
            if key not in leaderboard and key in previous:
                leaderboard[key] = previous[key]
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    LEADERBOARD_PATH.write_text(json.dumps(as_jsonable(leaderboard), indent=2), encoding="utf-8")
    return leaderboard


def update_state(rounds: list[dict], kept: list[dict], final: dict | None = None, expected_rounds: int = 5, factors_per_round: int = 10) -> None:
    lines = [
        "# Loopagent State",
        "",
        "## Current state",
        "",
        "- Branch: `session-2-qlib-rd-loop`.",
        "- Qlib dataset: 30 liquid US ETFs + 30 large-cap liquid equities, adjusted daily OHLCV, 2015-01-02 through 2026-12-01.",
        "- `ml_signals_v2.parquet`: " + ("present in `02_qlib_rd_loop/results/`." if SIGNALS_PATH.exists() else "not present yet."),
        "- `EXPERIMENTS.jsonl`: audit-preserving trial ledger; invalidated entries are retained and corrections are appended.",
        "",
        "## Active quality gates",
        "",
        "- Future-mutation leakage red-team: required pass.",
        "- Deflated Sharpe Ratio: `DSR >= 0.95` (independent auditor stage).",
        "- Probability of Backtest Overfitting: `PBO <= 0.30` (independent auditor stage).",
        "- Out-of-sample retention: `OOS Sharpe >= 50% of IS Sharpe` (independent auditor stage).",
        "",
        "## Temporal governance",
        "",
        f"- Train: {TRAIN_START} through {TRAIN_END}.",
        f"- Validation: {VALID_START} through {VALID_END}, with the final two label-horizon sessions purged when evaluating or fitting against locked holdout.",
        f"- Locked holdout: {HOLDOUT_START} through {HOLDOUT_END}; the original flawed run is invalidated and one user-authorized corrected superseding evaluation is frozen.",
        "- No forward filling or negative-lag factor references are permitted.",
        "",
        "## Autonomous R&D progress",
        "",
        f"- Completed rounds: {len(rounds)} / {expected_rounds}.",
        f"- Trials completed: {sum(r.get('trials', 0) for r in rounds)} / {expected_rounds * factors_per_round}.",
        f"- Kept factors: {len(kept)}.",
    ]
    if rounds:
        latest = rounds[-1]
        lines.append(f"- Latest round: {latest.get('round')} kept={latest.get('kept')} rejected={latest.get('rejected')}.")
    if final:
        lines.extend([
            "",
            "## Locked holdout",
            "",
            "- Corrected locked holdout evaluation has been executed and frozen; the original flawed evaluation is marked invalidated in `EXPERIMENTS.jsonl`.",
            f"- Net annualized return: {final.get('backtest', {}).get('annualized_return_net', 'n/a')}",
            f"- Net Sharpe: {final.get('backtest', {}).get('sharpe_net', 'n/a')}",
        ])
    lines.extend(["", "## Latest auditor diagnosis", "", "Independent auditor has not run yet.", ""])
    STATE_PATH.write_text("\n".join(lines), encoding="utf-8")


def write_report(baseline: dict | None, rounds: list[dict], kept: list[dict], final: dict | None = None) -> None:
    temporal = (final or {}).get("temporal_governance") or {}
    validation_end_display = temporal.get("validation_end_effective", VALID_END)
    lines = [
        "# Qlib RD-Agent-Style Autonomous Factor-Mining Report",
        "",
        "## Method",
        "",
        "- Data: public adjusted daily OHLCV ingested directly into Qlib binary format; no official Qlib demo dataset.",
        "- Reference architecture: alternating hypothesis/proposal, implementation, validation measurement, audit feedback, and iterative evolution patterned after RD-Agent(Q).",
        "- Baseline: Qlib `Alpha158` features with CPU tabular LightGBM and Ridge; final validation signals use annual expanding walk-forward refits, then one pre-holdout refit after feature selection is frozen.",
        "- Factor evaluation: validation-only cross-sectional RankIC, ICIR, rank turnover, coverage, leakage scan, and maximum Spearman correlation with already accepted factors.",
        "- The original flawed holdout run is retained as invalidated audit evidence; the user-authorized corrected superseding holdout is evaluated once after model selection, using Qlib `TopkDropoutStrategy` with 10 bps cost on open and close.",
        "",
        "## Temporal splits",
        "",
        "| split | start | end | use |",
        "|---|---:|---:|---|",
        f"| train | {TRAIN_START} | {TRAIN_END} | model fitting |",
        f"| validation | {VALID_START} | {validation_end_display} | factor audit, early stopping, permutation pruning (purged end) |",
        f"| locked holdout | {HOLDOUT_START} | {HOLDOUT_END} | one corrected final evaluation |",
        "",
    ]
    if baseline:
        vm = baseline.get("validation_metrics", {})
        lines.extend([
            "## Alpha158 baseline",
            "",
            "| model | validation RankIC | validation ICIR | observations |",
            "|---|---:|---:|---:|",
        ])
        for model in ["ridge", "lightgbm", "ensemble"]:
            m = vm.get(model, {})
            lines.append(f"| {model} | {m.get('rank_ic', float('nan')):.4f} | {m.get('icir', float('nan')):.4f} | {m.get('obs', 0)} |")
        lines.append("")
    lines.extend([
        "## Evolution rounds",
        "",
        "| round | trials | kept | rejected | mean abs RankIC |",
        "|---:|---:|---:|---:|---:|",
    ])
    for r in rounds:
        lines.append(f"| {r.get('round')} | {r.get('trials')} | {r.get('kept')} | {r.get('rejected')} | {r.get('mean_abs_rank_ic', float('nan')):.4f} |")
    lines.extend(["", "## Kept factor leaderboard", "", "| factor | family | RankIC | ICIR | turnover | max corr |", "|---|---|---:|---:|---:|---:|"])
    for row in sorted(kept, key=lambda x: abs((x.get("metrics") or {}).get("icir", 0)), reverse=True):
        m = row.get("metrics") or {}
        f = row.get("factor") or {}
        lines.append(
            f"| `{f.get('name')}` | {f.get('family')} | {m.get('rank_ic', float('nan')):.4f} | {m.get('icir', float('nan')):.4f} | {m.get('turnover', float('nan')):.4f} | {m.get('max_existing_corr', 0):.4f} |"
        )
    if not kept:
        all_trials = [e for e in read_experiments() if e.get("event") == "factor_trial"]
        current_trials = [e for e in all_trials if e.get("methodology_version") == METHODOLOGY_VERSION]
        trials = current_trials or [e for e in all_trials if e.get("status") != "invalidated_leakage_bug"]
        ranked = sorted(
            trials,
            key=lambda e: abs((e.get("metrics") or {}).get("rank_ic", 0.0)),
            reverse=True,
        )[:10]
        lines.extend([
            "",
            "No candidate survived all mandated audit gates; consequently no evolved factor was added to the final model.",
            "",
            "### Strongest rejected candidates",
            "",
            "| factor | round | RankIC | oriented ICIR | primary rejection |",
            "|---|---:|---:|---:|---|",
        ])
        for row in ranked:
            m = row.get("metrics") or {}
            f = row.get("factor") or {}
            reasons = row.get("rejection_reasons") or []
            lines.append(
                f"| `{f.get('name')}` | {row.get('round')} | {m.get('rank_ic', float('nan')):.4f} | {m.get('icir_oriented', float('nan')):.4f} | {reasons[0] if reasons else 'n/a'} |"
            )
    if final:
        bt = final.get("backtest", {})
        fm = final.get("holdout_signal_metrics", {}).get("ensemble", {})
        vm = final.get("validation_metrics", {}).get("ensemble", {})
        lines.extend([
            "",
            "## Final model and locked holdout",
            "",
            f"- Input features after permutation pruning: {final.get('pruned_feature_count')} of {final.get('initial_feature_count')}",
            f"- Kept evolved factors available to the model: {len(final.get('kept_factor_names', []))}",
            f"- Walk-forward validation ensemble RankIC: {vm.get('rank_ic', float('nan')):.4f}",
            f"- Validation net Sharpe: {(final.get('validation_metrics', {}).get('backtest') or {}).get('sharpe_net', float('nan')):.4f}",
            f"- Holdout ensemble RankIC: {fm.get('rank_ic', float('nan')):.4f}",
            f"- Holdout net annualized return: {bt.get('annualized_return_net', float('nan')):.4f}",
            f"- Holdout net total return: {bt.get('total_return_net', float('nan')):.4f} vs benchmark {bt.get('benchmark_total_return', float('nan')):.4f}",
            f"- Holdout net Sharpe: {bt.get('sharpe_net', float('nan')):.4f}",
            f"- Holdout max drawdown: {bt.get('max_drawdown_net', float('nan')):.4f}",
            f"- Holdout turnover-cost model: open_cost={bt.get('open_cost')}, close_cost={bt.get('close_cost')}",
            f"- Qlib terminal-step execution: requested end {bt.get('requested_end')}, final simulator session {bt.get('execution_end')}, terminal interval ending {bt.get('terminal_interval_end')}.",
            f"- Strict temporal purge: validation decision rows end {(final.get('temporal_governance') or {}).get('validation_end_effective')} so two-session labels never overlap locked holdout.",
        ])
        remediation = final.get("validation_remediation") or []
        if remediation:
            lines.extend([
                "",
                "### Post-holdout validation-only remediation",
                "",
                "These iterations were run only because the corrected holdout met the predeclared degradation trigger. They are hypotheses for the next research loop and did not alter the corrected locked-holdout evaluation.",
                "",
                "| iteration | variant | features | validation RankIC | validation net Sharpe |",
                "|---:|---|---:|---:|---:|",
            ])
            for row in remediation:
                met = row.get("validation_metrics") or {}
                ens = met.get("ensemble") or {}
                vbt = met.get("backtest") or {}
                lines.append(
                    f"| {row.get('iteration')} | `{row.get('name')}` | {row.get('feature_count')} | {ens.get('rank_ic', float('nan')):.4f} | {vbt.get('sharpe_net', float('nan')):.4f} |"
                )
    lines.extend([
        "",
        "## Leakage and reproducibility controls",
        "",
        "- Factor expressions are statically rejected if they contain negative `Ref` lags or forward-fill tokens.",
        "- Validation decision rows are purged by the full two-session forward-label horizon before locked holdout, and final pre-holdout fitting uses the same purge cutoff.",
        "- Annual walk-forward validation refits embargo the two decision rows whose forward labels would cross each prediction-year cutoff.",
        "- Terminal rows with current features but unavailable future labels are retained for inference while excluded from fitting and label-based metrics.",
        "- Rolling factors use a pre-validation burn-in window; rows with non-finite values are dropped, never forward-filled.",
        "- Redundancy is controlled with Spearman correlation against previously accepted factors.",
        "- Every kept and rejected trial is logged in `EXPERIMENTS.jsonl`; rejected scratch parquet artifacts are deleted after auditing.",
    ])
    REPORT_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")


def git_checkpoint(message: str, enabled: bool = True, extra_paths: list[Path] | None = None) -> None:
    if not enabled:
        return
    def run(cmd):
        return subprocess.run(cmd, cwd=ROOT, text=True, capture_output=True)
    add_paths = ["02_qlib_rd_loop", "STATE.md", "EXPERIMENTS.jsonl"]
    for path in extra_paths or []:
        try:
            add_paths.append(path.resolve().relative_to(ROOT.resolve()).as_posix())
        except Exception:
            pass
    run(["git", "add", *add_paths])
    commit = run(["git", "commit", "-m", message])
    if commit.returncode == 0:
        push = run(["git", "push"])
        if push.returncode != 0:
            print(f"WARNING: git push failed: {push.stderr[-500:]}", flush=True)
    elif "nothing to commit" not in (commit.stdout + commit.stderr).lower():
        print(f"WARNING: git commit failed: {commit.stderr[-500:]}", flush=True)


def run_factor_evolution(
    qlib_dir: Path,
    workers: int,
    auto_git: bool,
    num_rounds: int = 5,
    llm_provider: str = "none",
) -> tuple[list[dict], list[dict]]:
    validate_unique_names(factor_catalog())
    researcher = ResearcherAgent(RESULTS_DIR, llm_provider=llm_provider)
    SCRATCH_DIR.mkdir(parents=True, exist_ok=True)
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    all_trials: list[dict] = []
    kept: list[dict] = []
    rounds: list[dict] = []
    researcher_policy = "parallel_process_workers"

    for round_idx in range(1, num_rounds + 1):
        proposals, rationale = researcher.propose(round_idx, all_trials)
        payloads = [
            {
                "spec": spec.to_dict(),
                "qlib_dir": str(qlib_dir.resolve()),
                "scratch_dir": str(SCRATCH_DIR.resolve()),
            }
            for spec in proposals
        ]
        raw_results: list[dict] = []
        with ProcessPoolExecutor(max_workers=max(1, workers)) as pool:
            futures = {pool.submit(evaluate_candidate_worker, payload): payload for payload in payloads}
            for fut in as_completed(futures):
                try:
                    raw_results.append(fut.result())
                except Exception as exc:
                    payload = futures[fut]
                    raw_results.append(
                        {
                            "factor": payload["spec"],
                            "round": round_idx,
                            "status": "error",
                            "error": str(exc),
                            "rejection_reasons": ["worker_crash"],
                        }
                    )

        audited: list[dict] = []
        round_kept: list[dict] = []
        # Audit sequentially so same-round winners also become part of the
        # redundancy reference set.  Parallelism is confined to implementation/
        # testing; acceptance order is deterministic by factor name.
        for raw in sorted(raw_results, key=lambda r: r.get("factor", {}).get("name", "")):
            row = self_audit(raw, kept + round_kept)
            audited.append(row)
            if row["status"] == "kept":
                round_kept.append(row)
        rejected = [r for r in audited if r["status"] != "kept"]

        for row in rejected:
            path = Path(row.get("scratch_path", ""))
            if path.exists() and path.parent == SCRATCH_DIR:
                path.unlink(missing_ok=True)
                row["scratch_artifact_deleted"] = True

        for row in audited:
            row["event"] = "factor_trial"
            row["session"] = "session-2-qlib-rd-loop"
            row["methodology_version"] = METHODOLOGY_VERSION
            row["agent_protocol"] = {
                "researcher": "literature_informed_proposer",
                "coder_tester": researcher_policy,
                "self_audit": "rankic_icir_correlation_leakage_gates",
            }
            append_experiment(row)

        kept.extend(round_kept)
        all_trials.extend(audited)
        abs_ics = [abs((r.get("metrics") or {}).get("rank_ic", np.nan)) for r in audited]
        round_summary = {
            "round": round_idx,
            "methodology_version": METHODOLOGY_VERSION,
            "trials": len(audited),
            "kept": len(round_kept),
            "rejected": len(rejected),
            "mean_abs_rank_ic": float(np.nanmean(abs_ics)) if abs_ics else np.nan,
            "kept_factor_names": [r["factor"]["name"] for r in round_kept],
            "researcher_rationale": rationale,
        }
        rounds.append(round_summary)
        append_experiment({"event": "round_completed", **round_summary})
        update_leaderboard(kept, rounds)
        update_state(rounds, kept, expected_rounds=num_rounds)
        write_report(None, rounds, kept)
        git_checkpoint(f"Round {round_idx}: autonomous factor evolution", auto_git)
        print(f"round {round_idx}: trials={len(audited)} kept={len(round_kept)} rejected={len(rejected)}", flush=True)

    return kept, rounds


def load_kept_factor_panels(qlib_dir: Path, kept: list[dict]) -> pd.DataFrame:
    if not kept:
        return pd.DataFrame()
    init_qlib(qlib_dir)
    expressions = [row["factor"]["expression"] for row in kept]
    names = [row["factor"]["name"] for row in kept]
    return fetch_expressions(expressions, names, FULL_START, FULL_END)


def permutation_prune(models: dict, Xv: pd.DataFrame, yv_raw: pd.Series, index_v: pd.MultiIndex, feature_cols: list[str], seed: int = RANDOM_SEED) -> tuple[list[str], pd.DataFrame]:
    rng = np.random.default_rng(seed)
    base_pred = prediction_frame(index_v, models["lightgbm"].predict(np.ascontiguousarray(np.asarray(Xv), dtype=np.float32)), "value")
    base = rank_ic_metrics(base_pred, yv_raw)["rank_ic"]
    rows = []
    Xarr = np.ascontiguousarray(np.asarray(Xv), dtype=np.float32)
    for col_idx, col in enumerate(feature_cols):
        original = Xarr[:, col_idx].copy()
        Xarr[:, col_idx] = original[rng.permutation(len(original))]
        pred = prediction_frame(index_v, models["lightgbm"].predict(Xarr), "value")
        ic = rank_ic_metrics(pred, yv_raw)["rank_ic"]
        Xarr[:, col_idx] = original
        rows.append({"feature": col, "importance": float(base - ic), "base_rank_ic": base, "permuted_rank_ic": ic})
    imp = pd.DataFrame(rows).sort_values("importance", ascending=False)
    positive = imp.loc[imp["importance"] > 0, "feature"].tolist()
    if len(positive) < 10:
        positive = imp.head(min(10, len(imp)))["feature"].tolist()
    pruned = positive[:80]
    return pruned, imp


def validation_signal_frame(index: pd.MultiIndex, positions: np.ndarray, preds: pd.DataFrame, column: str = "ensemble") -> pd.Series:
    return prediction_frame(index[positions], preds.loc[positions, column].to_numpy(), column)


def sha256_file(path: Path) -> str | None:
    if not path.exists():
        return None
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def latest_locked_holdout_event() -> dict:
    events = [
        e
        for e in read_experiments()
        if e.get("event") == "locked_holdout_evaluation" and e.get("methodology_version") == METHODOLOGY_VERSION
    ]
    if not events:
        raise FileNotFoundError("no corrected locked-holdout evaluation is available in EXPERIMENTS.jsonl")
    return events[-1]


def export_production_model_spec(
    final: dict | None = None,
    output_path: Path = PRODUCTION_SPEC_PATH,
    signals_path: Path | None = None,
) -> dict:
    """Export the frozen model contract consumed by downstream auditor/execution sessions."""
    final = final or latest_locked_holdout_event()
    if signals_path is None:
        recorded_signals = final.get("signals_path")
        signals_path = resolve_recorded_artifact_path(recorded_signals) if recorded_signals else SIGNALS_PATH
    pruned_features = list(final.get("pruned_features") or [])
    if len(pruned_features) != int(final.get("pruned_feature_count") or -1):
        raise ValueError("locked-holdout event does not contain a consistent pruned feature list")
    leaderboard_model = {}
    if LEADERBOARD_PATH.exists():
        try:
            leaderboard_model = (json.loads(LEADERBOARD_PATH.read_text(encoding="utf-8")).get("final_model") or {})
        except Exception:
            leaderboard_model = {}
    # The locked-holdout ledger event is immutable.  Validation metrics may be
    # superseded in the leaderboard by leakage-corrected validation-only
    # evidence; use those corrected metrics while keeping holdout metrics frozen.
    validation_metrics = leaderboard_model.get("validation_metrics") or final.get("validation_metrics") or {}
    validation_remediation = leaderboard_model.get("validation_remediation") or final.get("validation_remediation") or []
    spec = {
        "schema_version": "loopagent.production_model_spec.v1",
        "generated_at": utc_now(),
        "source_session": final.get("session"),
        "methodology_version": final.get("methodology_version"),
        "source_evaluation_timestamp": final.get("timestamp"),
        "candidate_status": "frozen_corrected_locked_holdout_candidate",
        "temporal_splits": {
            "train": {"start": TRAIN_START, "end": TRAIN_END},
            "validation": {
                "start": VALID_START,
                "requested_end": (final.get("temporal_governance") or {}).get("validation_end_requested", VALID_END),
                "effective_end": (final.get("temporal_governance") or {}).get("validation_end_effective"),
            },
            "locked_holdout": {"start": HOLDOUT_START, "end": HOLDOUT_END},
            "label_expression": LABEL_EXPR,
            "label_forward_sessions": LABEL_FORWARD_SESSIONS,
            "strict_purge_gap_sessions": LABEL_FORWARD_SESSIONS,
            "final_fit_cutoff": (final.get("temporal_governance") or {}).get("final_fit_cutoff"),
        },
        "features": {
            "generator": "qlib.contrib.data.handler.Alpha158",
            "feature_count": len(pruned_features),
            "feature_names": pruned_features,
            "selection": "validation permutation importance on LightGBM; positive-importance features, maximum 80",
            "preprocessing": "per-date cross-sectional z-score; non-finite values converted to NaN then zero-filled after z-scoring",
            "evolved_factor_names": final.get("kept_factor_names", []),
        },
        "model_config": {
            **DEFAULT_MODEL_CONFIG,
            "objective": "regression",
            "random_seed": RANDOM_SEED,
            "ensemble": {
                "type": "fixed_linear",
                "ridge_weight": 1.0 - float(DEFAULT_MODEL_CONFIG["lightgbm_weight"]),
                "lightgbm_weight": float(DEFAULT_MODEL_CONFIG["lightgbm_weight"]),
                "orientation_sign": validation_metrics.get("ensemble_orientation_sign", 1.0),
            },
        },
        "rolling_validation_protocol": {
            "type": "annual_expanding_origin_walk_forward",
            "refit_frequency": "first prediction date of each calendar year",
            "label_embargo_sessions_before_prediction_cutoff": LABEL_FORWARD_SESSIONS,
            "lightgbm_early_stop_tail_fraction": 0.15,
            "ridge_fit_rows": "all eligible purged history",
            "folds": validation_metrics.get("rolling_fit_log", []),
        },
        "final_fit": {
            **(final.get("final_fit") or {}),
            "requested_prediction_cutoff": HOLDOUT_START,
            "purged_fit_cutoff": (final.get("temporal_governance") or {}).get("final_fit_cutoff"),
            "label_purge_sessions": LABEL_FORWARD_SESSIONS,
        },
        "lightgbm_best_iteration": final.get("lightgbm_best_iteration"),
        "inference": {
            "terminal_unlabeled_rows_retained": True,
            "train_predictions_exported": False,
            "prediction_columns": ["ridge", "lightgbm", "ensemble"],
            "primary_signal_column": "ensemble",
        },
        "backtest_contract": {
            "engine": "qlib.contrib.evaluate.backtest_daily",
            "strategy": "qlib.contrib.strategy.TopkDropoutStrategy",
            "topk": 10,
            "n_drop": 2,
            "method_sell": "bottom",
            "method_buy": "top",
            "benchmark": "SPY",
            "deal_price": "close",
            "open_cost": 0.001,
            "close_cost": 0.001,
            "terminal_interval_end": (final.get("backtest") or {}).get("terminal_interval_end"),
        },
        "evaluation_summary": {
            "validation_ensemble": validation_metrics.get("ensemble", {}),
            "validation_backtest": validation_metrics.get("backtest", {}),
            "holdout_ensemble": (final.get("holdout_signal_metrics") or {}).get("ensemble", {}),
            "holdout_backtest": final.get("backtest", {}),
            "degradation_assessment": final.get("degradation_assessment", {}),
            "validation_only_remediation": validation_remediation,
        },
        "artifacts": {
            "signals_path": portable_path(signals_path),
            "signals_sha256": sha256_file(signals_path),
            "leaderboard_path": portable_path(LEADERBOARD_PATH),
            "experiments_path": portable_path(EXPERIMENTS_PATH),
        },
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(as_jsonable(spec), indent=2) + "\n", encoding="utf-8")
    return spec


def assess_holdout_degradation(validation_metrics: dict, final_backtest: dict, holdout_signal_metrics: dict) -> dict:
    rank_ic = (holdout_signal_metrics.get("ensemble") or {}).get("rank_ic", np.nan)
    validation_sharpe = (validation_metrics.get("backtest") or {}).get("sharpe_net", np.nan)
    holdout_sharpe = final_backtest.get("sharpe_net", np.nan)
    reasons = []
    if not np.isfinite(rank_ic) or rank_ic <= MIN_ABS_RANKIC:
        reasons.append(f"holdout_rank_ic<={MIN_ABS_RANKIC}")
    if np.isfinite(validation_sharpe) and np.isfinite(holdout_sharpe) and holdout_sharpe < 0.5 * validation_sharpe:
        reasons.append("holdout_net_sharpe<50%_of_validation_net_sharpe")
    return {
        "triggered": bool(reasons),
        "reasons": reasons,
        "holdout_rank_ic": rank_ic,
        "validation_net_sharpe": validation_sharpe,
        "holdout_net_sharpe": holdout_sharpe,
    }


def remediation_specs(importance: pd.DataFrame) -> list[dict]:
    ranked = importance.sort_values("importance", ascending=False)["feature"].tolist()
    return [
        {
            "iteration": 1,
            "name": "top30_pruning_stronger_regularization",
            "feature_count": min(30, len(ranked)),
            "hypothesis": "A smaller positive-importance feature set plus stronger leaf, child-sample, and L2 constraints should reduce validation overfitting.",
            "model_config": {
                "ridge_alpha": 30.0,
                "n_estimators": 500,
                "learning_rate": 0.03,
                "num_leaves": 24,
                "subsample": 0.8,
                "colsample_bytree": 0.55,
                "reg_lambda": 32.0,
                "min_child_samples": 160,
                "lightgbm_weight": 0.55,
            },
        },
        {
            "iteration": 2,
            "name": "top20_pruning_conservative_balanced_ensemble",
            "feature_count": min(20, len(ranked)),
            "hypothesis": "A still smaller feature set with a balanced Ridge/LightGBM ensemble should reduce variance from nonlinear interaction chasing.",
            "model_config": {
                "ridge_alpha": 100.0,
                "n_estimators": 400,
                "learning_rate": 0.025,
                "num_leaves": 12,
                "subsample": 0.75,
                "colsample_bytree": 0.45,
                "reg_lambda": 80.0,
                "min_child_samples": 300,
                "lightgbm_weight": 0.5,
            },
        },
    ]


def run_validation_remediation_iterations(parts: dict, importance: pd.DataFrame) -> list[dict]:
    """Run validation-only pruning/regularization diagnostics after a degraded holdout.

    These iterations are deliberately not used to alter the already executed
    corrected holdout; they are logged as the next validation-only research step.
    """
    valid_pos = np.where(parts["valid"])[0]
    strict_end = parts["valid_end_effective"]
    ranked = importance.sort_values("importance", ascending=False)["feature"].tolist()
    results = []
    for spec in remediation_specs(importance):
        cols = ranked[: spec["feature_count"]]
        cfg = dict(spec["model_config"])
        preds, fit_log = rolling_validation_predictions(
            parts["X"][cols],
            parts["y_z"],
            parts["index"],
            parts["valid"],
            label_valid=parts["label_valid"],
            model_config=cfg,
        )
        pre = metrics_for_positional_predictions(parts["index"], valid_pos, preds, parts["y_raw"], "validation")
        raw_ic = (pre.get("ensemble") or {}).get("rank_ic", np.nan)
        sign = -1.0 if np.isfinite(raw_ic) and raw_ic < 0 else 1.0
        if sign < 0:
            preds["ensemble"] = -preds["ensemble"]
        metrics = metrics_for_positional_predictions(parts["index"], valid_pos, preds, parts["y_raw"], "validation")
        signal = validation_signal_frame(parts["index"], valid_pos, preds)
        backtest, _report = qlib_topk_backtest(signal, VALID_START, strict_end)
        metrics["backtest"] = backtest
        row = {
            "event": "validation_remediation_iteration",
            "session": "session-2-qlib-rd-loop",
            "methodology_version": METHODOLOGY_VERSION,
            "iteration": spec["iteration"],
            "name": spec["name"],
            "hypothesis": spec["hypothesis"],
            "uses_holdout_features_or_labels": False,
            "alters_corrected_holdout_evaluation": False,
            "walkforward_label_purge_applied": True,
            "feature_count": len(cols),
            "features": cols,
            "model_config": cfg,
            "orientation_sign": sign,
            "pre_orientation_ensemble_rank_ic": raw_ic,
            "validation_metrics": metrics,
            "rolling_fit_log": fit_log,
        }
        append_experiment(row)
        results.append(as_jsonable(row))
        print(
            f"remediation {spec['iteration']}: validation RankIC={(metrics.get('ensemble') or {}).get('rank_ic', np.nan):.4f} "
            f"net Sharpe={backtest.get('sharpe_net', np.nan):.4f}",
            flush=True,
        )
    return results


def append_remediation_hypotheses(remediation: list[dict], degradation: dict) -> None:
    if not remediation:
        return
    lines = [
        "",
        "## 2026-12-16 validation-only remediation after corrected locked holdout",
        "",
        f"- Trigger: {', '.join(degradation.get('reasons') or []) or 'not triggered'}.",
        "- These iterations are post-holdout diagnostics for the next research loop; they did not alter the corrected locked-holdout evaluation.",
    ]
    for row in remediation:
        metrics = row.get("validation_metrics") or {}
        ensemble = metrics.get("ensemble") or {}
        backtest = metrics.get("backtest") or {}
        lines.append(
            f"- Iteration {row.get('iteration')} `{row.get('name')}`: features={row.get('feature_count')}, "
            f"validation RankIC={ensemble.get('rank_ic', float('nan')):.4f}, "
            f"validation net Sharpe={backtest.get('sharpe_net', float('nan')):.4f}; "
            f"hypothesis: {row.get('hypothesis')}"
        )
    with (ROOT / "NEXT_HYPOTHESES.md").open("a", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def _stub_unused_cvxpy() -> None:
    """Avoid loading optional broken solver binaries for strategies we do not use."""
    if "cvxpy" not in sys.modules:
        sys.modules["cvxpy"] = types.ModuleType("cvxpy")


def qlib_topk_backtest(signal: pd.Series, start: str, end: str) -> tuple[dict, pd.DataFrame]:
    _stub_unused_cvxpy()
    from qlib.contrib.evaluate import backtest_daily
    from qlib.contrib.strategy import TopkDropoutStrategy

    sig = signal.copy()
    sig.name = "score"
    if list(sig.index.names) == ["instrument", "datetime"]:
        sig = sig.swaplevel().sort_index()
    strategy = TopkDropoutStrategy(signal=sig, topk=10, n_drop=2, method_sell="bottom", method_buy="top")
    # Qlib represents each daily step as [day, next_day).  The dataset writes
    # day_future.txt precisely so the terminal requested session has a right
    # endpoint and its close-to-close return is included instead of truncated.
    from qlib.data import D

    future_calendar = list(D.calendar(start_time=start, end_time=end, future=True))
    if not future_calendar or pd.Timestamp(future_calendar[-1]) < pd.Timestamp(end):
        raise ValueError(f"future calendar does not cover requested backtest end {end}")
    observed_calendar = list(D.calendar(start_time=end, end_time=end))
    if not observed_calendar or pd.Timestamp(observed_calendar[-1]) != pd.Timestamp(end):
        raise ValueError(f"requested backtest end {end} is a padded future date without observed calendar coverage")
    terminal_quotes = D.features(["SPY"], ["$close"], start_time=end, end_time=end)
    if terminal_quotes.empty or not np.isfinite(pd.to_numeric(terminal_quotes.iloc[:, 0], errors="coerce").dropna()).any():
        raise ValueError(f"requested backtest end {end} has no observed SPY closing price")
    full_future = list(D.calendar(future=True))
    end_pos = [i for i, x in enumerate(full_future) if pd.Timestamp(x) == pd.Timestamp(end)]
    if not end_pos or end_pos[0] + 1 >= len(full_future):
        raise ValueError(f"future calendar has no successor bar for terminal backtest session {end}")
    terminal_interval_end = str(pd.Timestamp(full_future[end_pos[0] + 1]).date())
    execution_end = end
    report, positions = backtest_daily(
        start_time=start,
        end_time=execution_end,
        strategy=strategy,
        account=1_000_000,
        benchmark="SPY",
        exchange_kwargs={
            "limit_threshold": None,
            "deal_price": "close",
            "open_cost": 0.001,
            "close_cost": 0.001,
            "min_cost": 0,
        },
    )
    ret = report["return"] - report["cost"]
    bench = report["bench"]
    net_curve = (1 + ret).cumprod()
    sharpe = float(ret.mean() / ret.std() * np.sqrt(252)) if ret.std() and np.isfinite(ret.std()) else np.nan
    downside = ret[ret < 0]
    sortino = float(ret.mean() / downside.std() * np.sqrt(252)) if len(downside) and downside.std() else np.nan
    metrics = {
        "annualized_return_net": float((net_curve.iloc[-1] ** (252 / max(1, len(ret)))) - 1),
        "total_return_net": float(net_curve.iloc[-1] - 1),
        "sharpe_net": sharpe,
        "sortino_net": sortino,
        "max_drawdown_net": float((net_curve / net_curve.cummax() - 1).min()),
        "benchmark_total_return": float((1 + bench).prod() - 1),
        "mean_daily_cost": float(report["cost"].mean()),
        "total_cost": float(report["cost"].sum()),
        "open_cost": 0.001,
        "close_cost": 0.001,
        "days": int(len(ret)),
        "positions_end": int(len(positions)) if positions is not None else None,
        "requested_end": end,
        "execution_end": execution_end,
        "terminal_interval_end": terminal_interval_end,
    }
    return metrics, report


def holdout_evaluation_exists() -> bool:
    return any(e.get("event") == "locked_holdout_evaluation" for e in read_experiments()) or HOLDOUT_LOCK.exists()


def final_ml_pipeline(
    qlib_dir: Path,
    kept: list[dict],
    rounds: list[dict],
    baseline: dict,
    force_holdout: bool = False,
    signals_path: Path = SIGNALS_PATH,
) -> dict:
    if holdout_evaluation_exists() and not force_holdout:
        raise RuntimeError("Locked holdout has already been evaluated; refusing a second look")

    alpha, alpha_cols = load_alpha158(qlib_dir)
    extra = load_kept_factor_panels(qlib_dir, kept)
    init_qlib(qlib_dir)
    parts = prepare_model_data(alpha, alpha_cols, extra)
    X, y_z, y_raw = parts["X"], parts["y_z"], parts["y_raw"]
    tr, va, ho = parts["train"], parts["valid"], parts["holdout"]

    Xtr, ytr = X.iloc[tr], y_z.iloc[tr]
    Xv, yv = X.iloc[va], y_z.iloc[va]
    initial_models = fit_tabular_models(Xtr, ytr, Xv, yv)
    index_v = parts["index"][va]
    yv_raw = y_raw.iloc[np.where(va)[0]]
    pruned_cols, importance = permutation_prune(initial_models, Xv, yv_raw, index_v, parts["feature_cols"])

    Xp = X[pruned_cols]
    valid_positions = np.where(va)[0]
    rolling_preds, rolling_fit_log = rolling_validation_predictions(
        Xp, y_z, parts["index"], va, label_valid=parts["label_valid"]
    )
    pre_orientation = metrics_for_positional_predictions(parts["index"], valid_positions, rolling_preds, y_raw, "validation")
    raw_ensemble_ic = (pre_orientation.get("ensemble") or {}).get("rank_ic", np.nan)
    ensemble_sign = -1.0 if np.isfinite(raw_ensemble_ic) and raw_ensemble_ic < 0 else 1.0
    if ensemble_sign < 0:
        rolling_preds["ensemble"] = -rolling_preds["ensemble"]
    validation_metrics = metrics_for_positional_predictions(parts["index"], valid_positions, rolling_preds, y_raw, "validation")
    validation_metrics["ensemble_orientation_sign"] = ensemble_sign
    validation_metrics["pre_orientation_ensemble_rank_ic"] = raw_ensemble_ic
    validation_metrics["rolling_fit_log"] = rolling_fit_log
    validation_signal = validation_signal_frame(parts["index"], valid_positions, rolling_preds)
    validation_backtest, validation_report = qlib_topk_backtest(validation_signal, VALID_START, parts["valid_end_effective"])
    validation_metrics["backtest"] = validation_backtest

    # Freeze model selection before reading holdout rows for evaluation.  The
    # production holdout model is then refit once on all pre-holdout history,
    # using only an interior pre-holdout tail for LightGBM early stopping.
    holdout_positions = np.where(ho)[0]
    holdout_index = parts["index"][ho]
    final_fit_cutoff = strict_preholdout_fit_cutoff()
    models, final_fit_meta = fit_expanding_window_models(
        Xp, y_z, parts["index"], pd.Timestamp(HOLDOUT_START), label_valid=parts["label_valid"]
    )
    holdout_fold = ensemble_predictions(models, Xp.iloc[holdout_positions])
    holdout_pred_df = pd.DataFrame(holdout_fold.to_numpy(), index=holdout_positions, columns=holdout_fold.columns)
    if ensemble_sign < 0:
        holdout_pred_df["ensemble"] = -holdout_pred_df["ensemble"]
    ensemble_signal = prediction_frame(holdout_index, holdout_pred_df.loc[holdout_positions, "ensemble"].to_numpy(), "ensemble")
    holdout_y = y_raw.iloc[holdout_positions]
    holdout_signal_metrics = {
        "ensemble": rank_ic_metrics(ensemble_signal, holdout_y),
        "ridge": rank_ic_metrics(prediction_frame(holdout_index, holdout_pred_df.loc[holdout_positions, "ridge"].to_numpy(), "ridge"), holdout_y),
        "lightgbm": rank_ic_metrics(prediction_frame(holdout_index, holdout_pred_df.loc[holdout_positions, "lightgbm"].to_numpy(), "lightgbm"), holdout_y),
    }
    backtest_metrics, report = qlib_topk_backtest(ensemble_signal, HOLDOUT_START, HOLDOUT_END)
    degradation = assess_holdout_degradation(validation_metrics, backtest_metrics, holdout_signal_metrics)

    # Persist model signals for validation and holdout.  Validation rows come
    # from annual expanding walk-forward refits; holdout rows come from the
    # final pre-holdout refit.  Train predictions are intentionally omitted.
    frames = []
    for positions, pred_df, split_name in [
        (valid_positions, rolling_preds, "validation"),
        (holdout_positions, holdout_pred_df, "locked_holdout"),
    ]:
        frames.append(
            pd.DataFrame(
                {
                    "datetime": parts["index"][positions].get_level_values("datetime"),
                    "instrument": parts["index"][positions].get_level_values("instrument"),
                    "ridge": pred_df.loc[positions, "ridge"].to_numpy(),
                    "lightgbm": pred_df.loc[positions, "lightgbm"].to_numpy(),
                    "ensemble": pred_df.loc[positions, "ensemble"].to_numpy(),
                    "split": split_name,
                }
            )
        )
    out = pd.concat(frames, ignore_index=True)
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    signals_path.parent.mkdir(parents=True, exist_ok=True)
    out.to_parquet(signals_path, index=False)
    importance.to_csv(RESULTS_DIR / "permutation_importance.csv", index=False)
    report.to_csv(RESULTS_DIR / "holdout_qlib_backtest_report.csv")
    validation_report.to_csv(RESULTS_DIR / "validation_qlib_backtest_report.csv")

    final = {
        "event": "locked_holdout_evaluation",
        "session": "session-2-qlib-rd-loop",
        "methodology_version": METHODOLOGY_VERSION,
        "kept_factor_names": [r["factor"]["name"] for r in kept],
        "initial_feature_count": len(parts["feature_cols"]),
        "pruned_feature_count": len(pruned_cols),
        "pruned_features": pruned_cols,
        "validation_metrics": validation_metrics,
        "holdout_signal_metrics": holdout_signal_metrics,
        "backtest": backtest_metrics,
        "signals_path": portable_path(signals_path),
        "lightgbm_best_iteration": int(getattr(models["lightgbm"], "best_iteration_", 0) or 0),
        "final_fit": final_fit_meta,
        "training_protocol": "strictly purged validation labels, annual expanding walk-forward validation refits, and one final purged pre-holdout refit",
        "temporal_governance": {
            "label_forward_sessions": LABEL_FORWARD_SESSIONS,
            "validation_end_requested": parts["valid_end_requested"],
            "validation_end_effective": parts["valid_end_effective"],
            "final_fit_cutoff": str(final_fit_cutoff.date()),
            "terminal_unlabeled_rows_retained_for_inference": True,
        },
        "corrected_methodology": {
            "supersedes_invalidated_evaluation": True,
            "strict_purge_gap_sessions": LABEL_FORWARD_SESSIONS,
            "terminal_session_return_included": True,
            "terminal_unlabeled_inference_rows_retained": int((parts["holdout"] & ~parts["label_valid"]).sum()),
        },
        "degradation_assessment": degradation,
    }
    final["timestamp"] = utc_now()
    append_experiment(final)
    HOLDOUT_LOCK.write_text(
        json.dumps({"executed_at": utc_now(), "event": "locked_holdout_evaluation", "holdout": [HOLDOUT_START, HOLDOUT_END]}, indent=2),
        encoding="utf-8",
    )
    update_leaderboard(
        kept,
        rounds,
        {
            "baseline": baseline,
            "final_model": {
                "pruned_feature_count": len(pruned_cols),
                "validation_metrics": validation_metrics,
                "holdout_signal_metrics": holdout_signal_metrics,
                "backtest": backtest_metrics,
            },
        },
    )
    export_production_model_spec(final, signals_path=signals_path)
    update_state(rounds, kept, final)
    write_report(baseline, rounds, kept, final)

    remediation = []
    if degradation["triggered"]:
        print("corrected holdout degraded; running two validation-only remediation iterations", flush=True)
        remediation = run_validation_remediation_iterations(parts, importance)
        append_remediation_hypotheses(remediation, degradation)
        append_experiment(
            {
                "event": "validation_remediation_completed",
                "session": "session-2-qlib-rd-loop",
                "trigger": degradation,
                "iterations": len(remediation),
                "validation_only": True,
                "altered_corrected_holdout_evaluation": False,
            }
        )
        final["validation_remediation"] = remediation
        update_leaderboard(
            kept,
            rounds,
            {
                "baseline": baseline,
                "final_model": {
                    "pruned_feature_count": len(pruned_cols),
                    "validation_metrics": validation_metrics,
                    "holdout_signal_metrics": holdout_signal_metrics,
                    "backtest": backtest_metrics,
                    "validation_remediation": remediation,
                },
            },
        )
        export_production_model_spec(final, signals_path=signals_path)
        update_state(rounds, kept, final)
        write_report(baseline, rounds, kept, final)
    return as_jsonable(final)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--qlib-dir", type=Path, default=Path("02_qlib_rd_loop/data/qlib_bin"))
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--rounds", type=int, default=5, help="number of autonomous factor-evolution rounds; ten candidates per round")
    parser.add_argument(
        "--llm-provider",
        choices=LLM_PROVIDERS,
        default="none",
        help="proposal backend; 'none' uses deterministic programmatic mutations at zero LLM cost",
    )
    parser.add_argument(
        "--output-signals",
        type=Path,
        default=None,
        help="parquet output path for validation/holdout ML signals; relative paths are repository-relative (default: frozen ledger path or 02_qlib_rd_loop/results/ml_signals_v2.parquet)",
    )
    parser.add_argument("--skip-baseline", action="store_true")
    parser.add_argument("--skip-evolution", action="store_true")
    parser.add_argument("--skip-final", action="store_true")
    parser.add_argument("--force-holdout", action="store_true", help="dangerous: ignore one-shot holdout lock")
    parser.add_argument("--export-production-spec-only", action="store_true", help="write production_model_spec.json from the frozen ledger and exit")
    parser.add_argument("--no-auto-git", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.rounds < 1:
        raise ValueError("--rounds must be positive")
    qlib_dir = resolve_repo_path(args.qlib_dir)
    requested_output_signals = resolve_repo_path(args.output_signals) if args.output_signals else None
    output_signals = requested_output_signals or SIGNALS_PATH
    if args.export_production_spec_only:
        export_production_model_spec(signals_path=requested_output_signals)
        print(json.dumps({"production_spec": portable_path(PRODUCTION_SPEC_PATH)}, indent=2), flush=True)
        return 0
    if not qlib_dir.exists():
        raise FileNotFoundError(f"Qlib binary directory does not exist: {qlib_dir}; run build_qlib_data.py first")
    auto_git = not args.no_auto_git
    if not args.skip_final and not args.force_holdout and holdout_evaluation_exists():
        raise RuntimeError("Locked holdout has already been evaluated; refusing to overwrite frozen artifacts")

    baseline = None
    if not args.skip_baseline:
        print("running Alpha158 LightGBM/Ridge baseline", flush=True)
        baseline = baseline_alpha158(qlib_dir)
        update_state([], [], expected_rounds=args.rounds)
        write_report(baseline, [], [])
        git_checkpoint("Add Alpha158 tabular baseline", auto_git)

    kept: list[dict] = []
    rounds: list[dict] = []
    if not args.skip_evolution:
        print(f"running {args.rounds} autonomous factor-evolution rounds with llm_provider={args.llm_provider}", flush=True)
        kept, rounds = run_factor_evolution(
            qlib_dir,
            args.workers,
            auto_git,
            num_rounds=args.rounds,
            llm_provider=args.llm_provider,
        )
    elif LEADERBOARD_PATH.exists():
        board = json.loads(LEADERBOARD_PATH.read_text(encoding="utf-8"))
        kept = board.get("kept_factors", [])
        rounds = board.get("rounds", [])

    if baseline is None:
        baseline = next((e for e in reversed(read_experiments()) if e.get("event") == "alpha158_baseline"), {})

    if not args.skip_final:
        print("freezing model and executing one locked-holdout evaluation", flush=True)
        final = final_ml_pipeline(
            qlib_dir,
            kept,
            rounds,
            baseline,
            force_holdout=args.force_holdout,
            signals_path=output_signals,
        )
        append_experiment({"event": "session2_pipeline_completed", "holdout_executed": True, "final_summary": final.get("backtest", {})})
        git_checkpoint("Finalize evolved factor ensemble and locked holdout", auto_git, extra_paths=[output_signals])
        print(json.dumps({"holdout": final["backtest"], "signals": portable_path(output_signals)}, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
