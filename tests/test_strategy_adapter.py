import importlib
import json

sa = importlib.import_module("04_nautilus_exec.strategy_adapter")


def test_missing_approved_strategies_uses_fallback(tmp_path):
    specs = sa.load_approved_strategies(tmp_path / "missing.json")
    assert len(specs) == 1
    assert specs[0].source == "fallback_vol_targeted_momentum"
    assert specs[0].name == "fallback_vol_targeted_momentum"


def test_approved_strategy_parameters_are_consumed(tmp_path):
    path = tmp_path / "approved.json"
    path.write_text(json.dumps({"approved_strategies": [{"name": "x", "parameters": {"lookback": 9, "volatility_lookback": 7, "target_volatility": 0.2, "max_weight": 0.7}}]}))
    spec = sa.load_approved_strategies(path)[0]
    assert spec.source == "approved_strategies.json"
    assert spec.lookback == 9
    assert spec.volatility_lookback == 7
    assert spec.target_volatility == 0.2
    assert spec.max_weight == 0.7
    cfg = sa.config_from_spec(spec, dead_band=0.04, order_id_tag="042")
    assert cfg.dead_band == 0.04
    assert str(cfg.instrument_id) == "LOOP.SIM"


def test_vectorized_weights_are_long_flat_and_bounded():
    vec = importlib.import_module("02_research.vectorized")
    closes = importlib.import_module("pandas").Series([100 + i * 0.2 for i in range(80)])
    weights = vec.momentum_vol_target_weights(closes, lookback=5, volatility_lookback=5)
    assert weights.min() >= 0.0
    assert weights.max() <= 1.0
