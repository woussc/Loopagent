from __future__ import annotations

import ast
import importlib.util
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]


def _load_qlib_audit():
    module_path = REPO_ROOT / "03_auditor_skfolio/qlib_audit.py"
    spec = importlib.util.spec_from_file_location("qlib_audit", module_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def test_loop_watchdog_real_data_workflow_config():
    wf_text = (REPO_ROOT / ".github/workflows/loop_watchdog.yml").read_text(encoding="utf-8")
    assert 'default: "gemini"' in wf_text
    assert 'cron: "0 22 * * 0"' in wf_text
    assert "real-data-research-loop:" in wf_text
    assert "01_autoresearch_vector.run_loop --iterations 5" in wf_text
    assert "03_auditor_skfolio/loop_runner.py --no-fetch --audit-only --signal-source qlib" in wf_text
    assert "orchestrator/autonomous_runner.py --execute --push --open-pr" in wf_text
    assert "DEVIN_API_KEY" not in wf_text


def test_qlib_audit_evaluates_real_session2_reports():
    qlib_audit = _load_qlib_audit()
    decision, artifacts, metadata = qlib_audit.evaluate_upstream_qlib(
        root=REPO_ROOT,
        n_trials=50,
        random_runs=100,
    )
    assert decision.valid is True
    assert decision.is_sharpe == pytest.approx(0.4796, abs=1e-3)
    assert decision.oos_sharpe == pytest.approx(0.6211, abs=1e-3)
    assert decision.retention_ratio > 1.29
    assert decision.dsr == pytest.approx(0.0752, abs=2e-3)
    assert decision.dsr < 0.95
    assert decision.passed is False
    assert any("DSR" in reason for reason in decision.reasons)
    assert metadata["mode"] == "upstream_qlib_audit"
    assert metadata["validation_rows"] == 730
    assert metadata["holdout_rows"] == 501
    assert "qlib_audit_summary" in artifacts
    assert not artifacts["qlib_audit_summary"].empty


def test_qlib_audit_missing_reports_raises(tmp_path: Path):
    qlib_audit = _load_qlib_audit()
    with pytest.raises(FileNotFoundError):
        qlib_audit.evaluate_upstream_qlib(root=tmp_path, n_trials=10, random_runs=20)


def test_gatekeeper_cli_exposes_signal_source_flag():
    source = (REPO_ROOT / "03_auditor_skfolio/gatekeeper_cli.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    assert "from qlib_audit import evaluate_upstream_qlib" in source
    assert '"--signal-source"' in source
    func_defs = {node.name: node for node in tree.body if isinstance(node, ast.FunctionDef)}
    assert "run_track_b_overfit" in func_defs
    arg_names = [arg.arg for arg in func_defs["run_track_b_overfit"].args.args]
    assert "signal_source" in arg_names


def test_execution_verifier_accepts_real_ohlcv_parquet():
    source = (REPO_ROOT / "04_nautilus_exec/execution_verifier.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    func_defs = {node.name: node for node in tree.body if isinstance(node, ast.FunctionDef)}
    assert "run_stress_matrix" in func_defs
    arg_names = [arg.arg for arg in func_defs["run_stress_matrix"].args.args]
    assert "ohlcv_path" in arg_names
    assert "data_mod.load_ohlcv_parquet" in source
    assert '"--ohlcv-parquet"' in source
    assert '"data_source": data_source' in source
