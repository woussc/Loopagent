import importlib

ev = importlib.import_module("04_nautilus_exec.execution_verifier")
cb = importlib.import_module("04_nautilus_exec.catalog_builder")
sa = importlib.import_module("04_nautilus_exec.strategy_adapter")
data_mod = importlib.import_module("01_data.ohlcv")


def test_event_backtest_smoke(tmp_path):
    frame = data_mod.generate_deterministic_ohlcv(rows=55, seed=9)
    catalog = cb.write_catalog(frame, tmp_path / "catalog", replace=True)
    bars = catalog.catalog.query_bars(identifiers=[str(catalog.bar_type)])
    result = ev.run_event_backtest(
        bars,
        sa.fallback_strategy_spec(),
        ev.STRESS_CASES[0],
        dead_band=0.03,
        work_dir=tmp_path,
        order_id_tag="777",
    )
    assert result["iterations"] == 55
    assert result["orders"] > 0
    assert result["fills"] > 0
    assert result["ending_equity"] > 0
    assert 0.0 <= result["turnover_fraction_starting_cash"] < 20.0


def test_ntick_slippage_model_offsets_prices():
    instrument = cb.make_instrument()
    model = ev.NTickSlippageFillModel(2)
    best = instrument.make_price(100.0)
    book = model.get_orderbook_for_fill_simulation(instrument, None, best, best)
    assert float(book.best_bid_price()) == 99.98
    assert float(book.best_ask_price()) == 100.02
