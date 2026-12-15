import importlib

cb = importlib.import_module("04_nautilus_exec.catalog_builder")
data_mod = importlib.import_module("01_data.ohlcv")


def test_catalog_round_trip(tmp_path):
    frame = data_mod.generate_deterministic_ohlcv(rows=40, seed=1)
    result = cb.write_catalog(frame, tmp_path / "catalog", replace=True)
    bars = cb.read_catalog_bars(result)
    assert len(result.catalog.instruments()) == 1
    assert len(bars) == 40
    assert str(result.bar_type) == "LOOP.SIM-1-DAY-LAST-EXTERNAL"
    assert bars[0].ts_event < bars[-1].ts_event


def test_ohlcv_validation_rejects_bad_rows():
    frame = data_mod.generate_deterministic_ohlcv(rows=35, seed=2)
    frame.loc[3, "high"] = frame.loc[3, "low"] - 1
    try:
        data_mod.normalize_ohlcv(frame)
    except ValueError as exc:
        assert "high" in str(exc)
    else:
        raise AssertionError("invalid OHLCV accepted")
