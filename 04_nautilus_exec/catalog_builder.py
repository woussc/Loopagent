from __future__ import annotations

import shutil
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

import pandas as pd
from nautilus_trader.model import Bar, BarAggregation, BarSpecification, BarType, Currency, Equity, InstrumentId, Price, PriceType, Quantity, Symbol, Venue
from nautilus_trader.persistence import ParquetDataCatalog

from importlib import import_module

ohlcv_mod = import_module("01_data.ohlcv")
generate_deterministic_ohlcv = ohlcv_mod.generate_deterministic_ohlcv
load_ohlcv_parquet = ohlcv_mod.load_ohlcv_parquet
normalize_ohlcv = ohlcv_mod.normalize_ohlcv

DEFAULT_SYMBOL = "LOOP"
DEFAULT_VENUE = "SIM"
BASE_MAKER_FEE = Decimal("0.0001")
BASE_TAKER_FEE = Decimal("0.0001")
USD = Currency.from_str("USD")


@dataclass
class CatalogBuildResult:
    catalog_path: Path
    catalog: ParquetDataCatalog
    instrument: Equity
    bar_type: BarType
    bars: list[Bar]
    frame: pd.DataFrame


def make_instrument(
    symbol: str = DEFAULT_SYMBOL,
    venue: str = DEFAULT_VENUE,
    fee_multiplier: float = 1.0,
) -> Equity:
    instrument_id = InstrumentId(Symbol(symbol), Venue(venue))
    multiplier = Decimal(str(fee_multiplier))
    return Equity(
        instrument_id=instrument_id,
        raw_symbol=Symbol(symbol),
        currency=USD,
        price_precision=2,
        price_increment=Price.from_str("0.01"),
        lot_size=Quantity.from_int(1),
        ts_event=0,
        ts_init=0,
        margin_init=Decimal(0),
        margin_maint=Decimal(0),
    )


def make_bar_type(instrument: Equity) -> BarType:
    return BarType(
        instrument.id,
        BarSpecification(1, BarAggregation.DAY, PriceType.LAST),
    )


def bars_from_ohlcv(frame: pd.DataFrame, instrument: Equity, bar_type: BarType | None = None) -> list[Bar]:
    clean = normalize_ohlcv(frame)
    bar_type = bar_type or make_bar_type(instrument)
    bars: list[Bar] = []
    for row in clean.itertuples(index=False):
        ts_ns = int(pd.Timestamp(row.timestamp).value)
        bars.append(
            Bar(
                bar_type=bar_type,
                open=instrument.make_price(float(row.open)),
                high=instrument.make_price(float(row.high)),
                low=instrument.make_price(float(row.low)),
                close=instrument.make_price(float(row.close)),
                volume=instrument.make_qty(int(row.volume)),
                ts_event=ts_ns,
                ts_init=ts_ns,
            )
        )
    return bars


def write_catalog(
    frame: pd.DataFrame,
    catalog_path: str | Path,
    symbol: str = DEFAULT_SYMBOL,
    venue: str = DEFAULT_VENUE,
    fee_multiplier: float = 1.0,
    replace: bool = False,
) -> CatalogBuildResult:
    """Write normalized Parquet OHLCV rows into a Nautilus ``ParquetDataCatalog``."""
    path = Path(catalog_path).resolve()
    if replace and path.exists():
        shutil.rmtree(path)
    path.mkdir(parents=True, exist_ok=True)
    catalog = ParquetDataCatalog(str(path))
    instrument = make_instrument(symbol=symbol, venue=venue, fee_multiplier=fee_multiplier)
    bar_type = make_bar_type(instrument)
    bars = bars_from_ohlcv(frame, instrument, bar_type)
    catalog.write_instruments([instrument])
    catalog.write_bars(bars)
    return CatalogBuildResult(
        catalog_path=path,
        catalog=catalog,
        instrument=instrument,
        bar_type=bar_type,
        bars=bars,
        frame=normalize_ohlcv(frame),
    )


def load_or_generate_catalog(
    catalog_path: str | Path,
    parquet_path: str | Path | None = None,
    rows: int = 180,
    seed: int = 734,
    replace: bool = True,
) -> CatalogBuildResult:
    frame = load_ohlcv_parquet(parquet_path) if parquet_path else generate_deterministic_ohlcv(rows=rows, seed=seed)
    return write_catalog(frame, catalog_path, replace=replace)


def read_catalog_bars(result: CatalogBuildResult) -> list[Bar]:
    return result.catalog.query_bars(identifiers=[str(result.bar_type)])
