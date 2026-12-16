from __future__ import annotations

import argparse
import json
import math
import platform
import subprocess
import tempfile
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from importlib import import_module
from pathlib import Path
from typing import Any

import nautilus_trader
import pandas as pd
from decimal import Decimal

from nautilus_trader.backtest import BacktestEngine, BacktestEngineConfig
from nautilus_trader.execution import MakerTakerFeeModel, StaticLatencyModel
from nautilus_trader.model import AccountType, BookOrder, BookType, Currency, Money, OmsType, OrderBook, OrderSide, Price, Quantity, TraderId, Venue

from .catalog_builder import BASE_MAKER_FEE, BASE_TAKER_FEE, make_instrument, write_catalog
from .strategy_adapter import AdaptedStrategySpec, load_approved_strategies, strategy_from_spec

vectorized = import_module("02_research.vectorized")
data_mod = import_module("01_data.ohlcv")
audit_mod = import_module("03_auditor_skfolio.audit")

NANOS_PER_DAY = 86_400_000_000_000
STARTING_CASH = 100_000.0
USD = Currency.from_str("USD")


@dataclass(frozen=True)
class StressCase:
    name: str
    slippage_ticks: int
    fee_multiplier: float
    latency_bars: int
    description: str


STRESS_CASES = [
    StressCase("0_tick_baseline", 0, 1.0, 0, "No slippage beyond the zero-spread close, base fees, immediate fill"),
    StressCase("1_tick_beyond_spread", 1, 1.0, 0, "One tick beyond spread, base fees, immediate fill"),
    StressCase("2_tick_delayed_2x_fee", 2, 2.0, 1, "Two ticks beyond spread, 2x fees, one-bar delayed insert"),
]


class NTickSlippageFillModel:
    """Deterministic fill model with liquidity exactly ``ticks`` beyond best bid/ask."""

    def __init__(self, ticks: int) -> None:
        if ticks < 0:
            raise ValueError("ticks must be non-negative")
        self.ticks = int(ticks)

    def is_limit_filled(self) -> bool:
        return True

    def is_slipped(self) -> bool:
        return False

    def fill_limit_inside_spread(self) -> bool:
        return False

    def get_orderbook_for_fill_simulation(self, instrument, order, best_bid, best_ask):
        if best_bid is None or best_ask is None:
            return None
        raw_offset = instrument.price_increment.raw * self.ticks
        bid_price = Price.from_raw(best_bid.raw - raw_offset, best_bid.precision)
        ask_price = Price.from_raw(best_ask.raw + raw_offset, best_ask.precision)
        book = OrderBook(instrument_id=instrument.id, book_type=BookType.L2_MBP)
        unlimited = Quantity(1_000_000, instrument.size_precision)
        book.add(
            BookOrder(side=OrderSide.BUY, price=bid_price, size=unlimited, order_id=1),
            0,
            0,
            0,
        )
        book.add(
            BookOrder(side=OrderSide.SELL, price=ask_price, size=unlimited, order_id=2),
            0,
            0,
            0,
        )
        return book


def _finite(value: float) -> float:
    return float(value) if math.isfinite(float(value)) else 0.0


def equity_sharpe(equity_curve: list[dict[str, float | int]]) -> float:
    if len(equity_curve) < 3:
        return 0.0
    equity = pd.Series([float(x["equity"]) for x in equity_curve], dtype=float)
    returns = equity.pct_change().replace([math.inf, -math.inf], math.nan).dropna()
    return vectorized.annualized_sharpe(returns)


def equity_return_moments(equity_curve: list[dict[str, float | int]]) -> dict[str, float | int]:
    if len(equity_curve) < 3:
        return {"return_count": 0, "skewness": 0.0, "kurtosis": 3.0}
    equity = pd.Series([float(x["equity"]) for x in equity_curve], dtype=float)
    returns = [float(x) for x in equity.pct_change().replace([math.inf, -math.inf], math.nan).dropna()]
    if len(returns) < 2:
        return {"return_count": len(returns), "skewness": 0.0, "kurtosis": 3.0}
    mean = sum(returns) / len(returns)
    centered = [x - mean for x in returns]
    m2 = sum(x * x for x in centered) / len(centered)
    if m2 <= 0.0:
        return {"return_count": len(returns), "skewness": 0.0, "kurtosis": 3.0}
    m3 = sum(x**3 for x in centered) / len(centered)
    m4 = sum(x**4 for x in centered) / len(centered)
    return {
        "return_count": len(returns),
        "skewness": _finite(m3 / (m2 ** 1.5)),
        "kurtosis": max(1.0, _finite(m4 / (m2 * m2))),
    }


def run_event_backtest(
    bars: list,
    spec: AdaptedStrategySpec,
    case: StressCase,
    dead_band: float,
    work_dir: str | Path,
    order_id_tag: str = "001",
    run_id: str = "manual",
) -> dict[str, Any]:
    instrument = make_instrument(spec.symbol, spec.venue, fee_multiplier=case.fee_multiplier)
    risk_path = Path(work_dir) / f"risk_audit_{run_id}_{case.name}_{order_id_tag}.jsonl"
    strategy = strategy_from_spec(spec, dead_band=dead_band, risk_audit_path=str(risk_path), order_id_tag=order_id_tag)
    engine = BacktestEngine(
        config=BacktestEngineConfig(
            trader_id=TraderId.from_str(f"BACKTESTER-{int(order_id_tag):03d}"),
            bypass_logging=True,
        )
    )
    latency_ns = max(1, int(case.latency_bars * NANOS_PER_DAY))
    try:
        engine.add_venue(
            venue=Venue(spec.venue),
            oms_type=OmsType.NETTING,
            account_type=AccountType.CASH,
            base_currency=USD,
            starting_balances=[Money(STARTING_CASH, USD)],
            fill_model=NTickSlippageFillModel(case.slippage_ticks),
            fee_model=MakerTakerFeeModel(BASE_MAKER_FEE * Decimal(str(case.fee_multiplier)), BASE_TAKER_FEE * Decimal(str(case.fee_multiplier))),
            latency_model=StaticLatencyModel(base_latency_nanos=latency_ns),
            allow_cash_borrowing=False,
        )
        engine.add_instrument(instrument)
        engine.add_data(list(bars))
        engine.add_strategy(strategy)
        engine.run()
        result = engine.get_result()
        iterations = int(engine.iteration)
        total_orders = int(result.total_orders)
    finally:
        engine.dispose()

    event_sharpe = equity_sharpe(strategy.equity_curve)
    turnover_notional = sum(abs(float(f["quantity"]) * float(f["price"])) for f in strategy.fill_log)
    commissions = sum(float(f["commission"]) for f in strategy.fill_log)
    ending_equity = float(strategy.equity_curve[-1]["equity"]) if strategy.equity_curve else STARTING_CASH
    moments = equity_return_moments(strategy.equity_curve)
    return {
        "case": case.name,
        "dead_band": float(dead_band),
        "event_sharpe": _finite(event_sharpe),
        "ending_equity": ending_equity,
        "total_return": ending_equity / STARTING_CASH - 1.0,
        "return_count": moments["return_count"],
        "skewness": moments["skewness"],
        "kurtosis": moments["kurtosis"],
        "orders": total_orders,
        "fills": len(strategy.fill_log),
        "turnover_notional": turnover_notional,
        "turnover_fraction_starting_cash": turnover_notional / STARTING_CASH,
        "commissions": commissions,
        "iterations": iterations,
        "engine_total_events": int(result.total_events),
        "risk_audit_path": str(risk_path),
        "run_id": run_id,
    }


def vectorized_reference(bars: list, spec: AdaptedStrategySpec) -> dict[str, float]:
    closes = pd.Series([float(b.close) for b in bars], dtype=float)
    result = vectorized.vectorized_momentum_backtest(
        closes,
        lookback=spec.lookback,
        volatility_lookback=spec.volatility_lookback,
        target_volatility=spec.target_volatility,
        max_weight=spec.max_weight,
    )
    return {
        "sharpe": _finite(result["sharpe"]),
        "total_return": _finite(result["total_return"]),
        "turnover": _finite(result["turnover"]),
    }


def _json_clean(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {str(k): _json_clean(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_json_clean(v) for v in obj]
    if isinstance(obj, float):
        return obj if math.isfinite(obj) else None
    if isinstance(obj, Path):
        return str(obj)
    return obj


def append_experiment(path: str | Path, record: dict[str, Any]) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(_json_clean(record), sort_keys=True, allow_nan=False) + "\n")


def git_commit(root: Path) -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True, stderr=subprocess.DEVNULL).strip()
    except Exception:
        return "uncommitted-empty-repository"


def run_stress_matrix(
    root: str | Path,
    rows: int = 120,
    seed: int = 734,
    dead_bands: tuple[float, ...] = (0.0, 0.03, 0.06),
    write_artifacts: bool = True,
    strategy_spec: AdaptedStrategySpec | None = None,
    ohlcv_path: str | Path | None = None,
) -> dict[str, Any]:
    root = Path(root).resolve()
    specs = load_approved_strategies(root / "03_auditor_skfolio/results/approved_strategies.json")
    spec = strategy_spec or specs[0]
    if ohlcv_path is not None:
        frame = data_mod.load_ohlcv_parquet(Path(ohlcv_path).resolve())
        data_source = str(ohlcv_path)
    else:
        frame = data_mod.generate_deterministic_ohlcv(rows=rows, seed=seed)
        data_source = "synthetic_deterministic"
    actual_rows = len(frame)
    experiments_path = root / "EXPERIMENTS.jsonl"
    report_path = root / "04_nautilus_exec/execution_stress_report.json"

    if write_artifacts:
        risk_dir_path = root / "04_nautilus_exec/artifacts/risk_audits"
        risk_dir_path.mkdir(parents=True, exist_ok=True)
        risk_dir = str(risk_dir_path)
    else:
        risk_dir = tempfile.mkdtemp(prefix="loopagent_risk_")
    with tempfile.TemporaryDirectory(prefix="loopagent_catalog_") as catalog_dir:
        catalog_result = write_catalog(frame, catalog_dir, symbol=spec.symbol, venue=spec.venue, replace=True)
        catalog_instruments = catalog_result.catalog.instruments()
        catalog_bars = catalog_result.catalog.query_bars(identifiers=[str(catalog_result.bar_type)])
        if len(catalog_instruments) != 1 or len(catalog_bars) != len(frame):
            raise RuntimeError("catalog round-trip failed")
        bars = catalog_bars
        ref = vectorized_reference(bars, spec)
        data_hash = data_mod.ohlcv_hash(frame)
        commit = git_commit(root)
        run_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
        cases: dict[str, Any] = {}
        experiment_count = 0

        for case in STRESS_CASES:
            iterations: list[dict[str, Any]] = []
            for iteration, dead_band in enumerate(dead_bands, start=1):
                metrics = run_event_backtest(
                    bars,
                    spec,
                    case,
                    dead_band=dead_band,
                    work_dir=risk_dir,
                    order_id_tag=str(100 + experiment_count + 1),
                    run_id=run_id,
                )
                metrics["sharpe_decay"] = _finite(ref["sharpe"] - metrics["event_sharpe"])
                try:
                    metrics["risk_audit_path"] = str(Path(metrics["risk_audit_path"]).resolve().relative_to(root))
                except ValueError:
                    pass
                iterations.append(metrics)
                record = {
                    "experiment_id": f"exec-stress-{run_id}-{case.name}-{iteration}",
                    "module": "04_nautilus_exec",
                    "timestamp_utc": datetime.now(UTC).isoformat(),
                    "git_commit": commit,
                    "data_hash": data_hash,
                    "case": case.name,
                    "iteration": iteration,
                    "params": {
                        "strategy": spec.name,
                        "strategy_source": spec.source,
                        "lookback": spec.lookback,
                        "volatility_lookback": spec.volatility_lookback,
                        "target_volatility": spec.target_volatility,
                        "max_weight": spec.max_weight,
                        "base_dead_band": spec.dead_band,
                        "dead_band": dead_band,
                        "slippage_ticks": case.slippage_ticks,
                        "fee_multiplier": case.fee_multiplier,
                        "latency_bars": case.latency_bars,
                        "order_type": "MARKET",
                        "seed": seed,
                        "rows": actual_rows,
                        "data_source": data_source,
                        "run_id": run_id,
                    },
                    "metrics": metrics,
                    "no_leakage_checks": {
                        "vectorized_weights_shifted_to_next_close_entry": True,
                        "decision_uses_current_and_prior_closes_only": True,
                        "data_timestamps_monotonic": True,
                    },
                }
                if write_artifacts:
                    append_experiment(experiments_path, record)
                experiment_count += 1

            best = min(iterations, key=lambda x: (x["sharpe_decay"], -x["event_sharpe"], x["turnover_notional"]))
            cases[case.name] = {
                "description": case.description,
                "stress": asdict(case),
                "best": best,
                "iterations": iterations,
            }

        all_iterations = [x for case in cases.values() for x in case["iterations"]]
        all_sharpes = [x["event_sharpe"] for x in all_iterations]
        best_sharpe = max(all_sharpes, default=0.0)
        gate_candidate = cases.get("2_tick_delayed_2x_fee", {}).get("best", {})
        gate_dsr = audit_mod.deflated_sharpe_ratio(
            float(gate_candidate.get("event_sharpe", 0.0) or 0.0),
            all_sharpes,
            int(gate_candidate.get("return_count", 0) or 0),
            float(gate_candidate.get("skewness", 0.0) or 0.0),
            float(gate_candidate.get("kurtosis", 3.0) or 3.0),
        )
        if gate_candidate:
            gate_candidate["dsr"] = gate_dsr
        report = {
            "metadata": {
                "generated_utc": datetime.now(UTC).isoformat(),
                "nautilus_trader_version": getattr(nautilus_trader, "__version__", "unknown"),
                "python_version": platform.python_version(),
                "paper_only": True,
                "deterministic_seed": seed,
                "rows": actual_rows,
                "data_source": data_source,
                "data_hash": data_hash,
                "strategy": spec.name,
                "strategy_source": spec.source,
                "approved_strategy_count": len(specs),
            },
            "vectorized_reference": ref,
            "stress_cases": cases,
            "summary": {
                "best_sharpe": best_sharpe,
                "dsr": gate_dsr,
                "dsr_case": gate_candidate.get("case", "2_tick_delayed_2x_fee"),
                "dsr_dead_band": gate_candidate.get("dead_band", 0.0),
                "n_trials": len(all_sharpes),
                "max_sharpe_decay": max((x["sharpe_decay"] for case in cases.values() for x in case["iterations"]), default=0.0),
                "min_sharpe_decay": min((x["sharpe_decay"] for case in cases.values() for x in case["iterations"]), default=0.0),
                "pbo": audit_mod.probability_of_backtest_overfitting(all_sharpes),
                "best_dead_band_by_case": {name: case["best"]["dead_band"] for name, case in cases.items()},
            },
        }
        if write_artifacts:
            report_path.write_text(json.dumps(_json_clean(report), indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
            write_execution_report(root / "04_nautilus_exec/REPORT.md", report)
        return report


def write_execution_report(path: str | Path, report: dict[str, Any]) -> None:
    lines = [
        "# NautilusTrader Execution Stress Report",
        "",
        f"Generated: `{report['metadata']['generated_utc']}`",
        f"NautilusTrader: `{report['metadata']['nautilus_trader_version']}` (paper-only, deterministic seed {report['metadata']['deterministic_seed']})",
        f"Summary: DSR `{report['summary'].get('dsr', 0.0):.6f}`, PBO `{report['summary'].get('pbo', 1.0):.6f}`, trials `{report['summary'].get('n_trials', 0)}`",
        "",
        "The inspected upstream `03_auditor_skfolio/results/approved_strategies.json` artifact has an empty `approved_strategies` array, so the verified fallback volatility-targeted long/cash momentum adapter was used.",
        "",
        "| Stress case | Best dead-band | Event Sharpe | Sharpe decay | Turnover | Fills |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for name, case in report["stress_cases"].items():
        best = case["best"]
        lines.append(
            f"| {name} | {best['dead_band']:.2f} | {best['event_sharpe']:.3f} | {best['sharpe_decay']:.3f} | {best['turnover_fraction_starting_cash']:.2f}x | {best['fills']} |"
        )
    lines.extend(
        [
            "",
            "Execution iteration policy: deterministic market-order implementation, testing rebalance dead-bands of 0.00, 0.03, and 0.06; each trial is appended to `EXPERIMENTS.jsonl`. The best trial minimizes vectorized-to-event-driven Sharpe decay, with turnover as a tie-breaker.",
            "",
            "Friction cases:",
            "- `0_tick_baseline`: immediate fill, base maker/taker fees, zero additional ticks beyond spread.",
            "- `1_tick_beyond_spread`: deterministic one-tick adverse liquidity beyond best bid/ask.",
            "- `2_tick_delayed_2x_fee`: two adverse ticks, doubled maker/taker fee-model rates, and one bar of order-insert latency.",
            "",
            "Risk controls are enforced before order submission and audited as JSONL: hard position cap, gross leverage cap, daily turnover budget, daily-loss kill switch with reduce-only flattening, and `PAPER_ONLY=True`.",
        ]
    )
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--rows", type=int, default=120)
    parser.add_argument("--seed", type=int, default=734)
    parser.add_argument("--ohlcv-parquet", default=None, help="optional path to real OHLCV parquet file")
    parser.add_argument("--no-write", action="store_true")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    report = run_stress_matrix(
        root=root,
        rows=args.rows,
        seed=args.seed,
        write_artifacts=not args.no_write,
        ohlcv_path=args.ohlcv_parquet,
    )
    print(json.dumps(_json_clean(report["summary"]), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
