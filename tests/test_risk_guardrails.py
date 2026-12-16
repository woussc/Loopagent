import importlib
import json

rg = importlib.import_module("04_nautilus_exec.risk_guardrails")
DAY = 86_400_000_000_000
T0 = 1_704_067_200_000_000_000


def test_position_cap_adjusts_order_and_writes_audit(tmp_path):
    audit = tmp_path / "risk.jsonl"
    risk = rg.RiskGuardrails(rg.RiskLimits(max_position_qty=100, max_gross_leverage=1.0, max_daily_turnover=1.0), audit)
    decision = risk.authorize_order(T0, "LOOP.SIM", "BUY", 500, 100.0, 0, 100_000.0)
    assert decision.allowed
    assert decision.quantity == 100
    assert "position_cap_adjusted" in decision.reasons
    rows = [json.loads(x) for x in audit.read_text().splitlines()]
    assert rows[-1]["paper_only"] is True


def test_leverage_and_turnover_adjust_order(tmp_path):
    risk = rg.RiskGuardrails(rg.RiskLimits(max_position_qty=1000, max_gross_leverage=0.8, max_daily_turnover=0.5), tmp_path / "risk.jsonl")
    decision = risk.authorize_order(T0, "LOOP.SIM", "BUY", 900, 100.0, 0, 100_000.0)
    assert decision.allowed
    assert decision.quantity == 500
    assert "gross_leverage_adjusted" in decision.reasons
    assert "daily_turnover_adjusted" in decision.reasons


def test_daily_loss_kill_switch_requires_flatten_and_blocks_new_exposure(tmp_path):
    risk = rg.RiskGuardrails(rg.RiskLimits(max_daily_loss_pct=0.02), tmp_path / "risk.jsonl")
    assert not risk.update_market(T0, 100_000.0, 0.0)
    assert risk.update_market(T0 + DAY, 97_000.0, 10_000.0)
    blocked = risk.authorize_order(T0 + DAY, "LOOP.SIM", "BUY", 10, 100.0, 100, 97_000.0)
    assert not blocked.allowed
    assert "halted_only_reduce_only" in blocked.reasons
    flatten = risk.authorize_order(T0 + DAY, "LOOP.SIM", "SELL", 100, 100.0, 100, 97_000.0, reduce_only=True)
    assert flatten.allowed
    assert flatten.quantity == 100


def test_live_routing_is_not_implemented():
    risk = rg.RiskGuardrails(rg.RiskLimits(paper_only=False))
    try:
        risk.authorize_order(T0, "LOOP.SIM", "BUY", 1, 100.0, 0, 100_000.0)
    except RuntimeError as exc:
        assert "PAPER_ONLY" in str(exc)
    else:
        raise AssertionError("live routing unexpectedly enabled")
