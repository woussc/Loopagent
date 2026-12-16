from pathlib import Path


def test_workflow_runs_autonomous_runner_without_devin_key():
    text = Path(".github/workflows/loop_watchdog.yml").read_text(encoding="utf-8")
    assert "orchestrator/autonomous_runner.py --execute --push --open-pr" in text
    assert "ubuntu-latest" in text
    assert "schedule:" in text
    assert "workflow_dispatch:" in text
    assert "secrets.GITHUB_TOKEN" in text
    assert "DEVIN_API_KEY" not in text
    assert "spawn_next_session.py" not in text


def test_legacy_devin_script_is_optional_file_only():
    assert Path("orchestrator/legacy_devin.py").exists()
    assert not Path("orchestrator/spawn_next_session.py").exists()


def test_makefile_and_dockerfile_expose_same_loop():
    makefile = Path("Makefile").read_text(encoding="utf-8")
    dockerfile = Path("Dockerfile").read_text(encoding="utf-8")
    for target in ("setup", "run-loop", "audit", "stress-test"):
        assert f"{target}:" in makefile
    assert "python:3.13-slim" in dockerfile
    assert "orchestrator/autonomous_runner.py" in dockerfile


def test_readme_documents_five_step_devin_free_activation():
    text = Path("README.md").read_text(encoding="utf-8")
    assert "## 5-step Devin-free activation guide" in text
    assert "GEMINI_API_KEY" in text
    assert "OPENAI_API_KEY" in text
    assert "python orchestrator/autonomous_runner.py --execute" in text
    assert "no `DEVIN_API_KEY` is required" in text
