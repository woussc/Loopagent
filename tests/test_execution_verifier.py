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
    assert "manual" in result["risk_audit_path"]


def test_ntick_slippage_model_offsets_prices():
    instrument = cb.make_instrument()
    model = ev.NTickSlippageFillModel(2)
    best = instrument.make_price(100.0)
    book = model.get_orderbook_for_fill_simulation(instrument, None, best, best)
    assert float(book.best_bid_price()) == 99.98
    assert float(book.best_ask_price()) == 100.02


def test_stress_matrix_reruns_preserve_unique_ledgers_and_audits(tmp_path):
    (tmp_path / "04_nautilus_exec").mkdir()
    report = ev.run_stress_matrix(tmp_path, rows=30, seed=3, dead_bands=(0.0,), write_artifacts=True)
    ev.run_stress_matrix(tmp_path, rows=30, seed=3, dead_bands=(0.0,), write_artifacts=True)
    assert report["summary"]["dsr_case"] == "2_tick_delayed_2x_fee"
    assert report["summary"]["dsr"] == report["stress_cases"]["2_tick_delayed_2x_fee"]["best"]["dsr"]
    rows = [__import__("json").loads(line) for line in (tmp_path / "EXPERIMENTS.jsonl").read_text().splitlines()]
    assert len(rows) == 6
    assert len({row["experiment_id"] for row in rows}) == 6
    audits = list((tmp_path / "04_nautilus_exec/artifacts/risk_audits").glob("*.jsonl"))
    assert len(audits) == 6
    assert len({row["metrics"]["risk_audit_path"] for row in rows}) == 6
