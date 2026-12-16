from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Self

import numpy as np
from nautilus_trader.model import Bar, BarType, InstrumentId, OrderSide, Quantity
from nautilus_trader.trading import Strategy, StrategyConfig

from .risk_guardrails import RiskGuardrails, RiskLimits

TRADING_DAYS = 252
DEFAULT_APPROVED_PATH = Path("03_auditor_skfolio/results/approved_strategies.json")


@dataclass(frozen=True)
class AdaptedStrategySpec:
    name: str
    symbol: str = "LOOP"
    venue: str = "SIM"
    lookback: int = 20
    volatility_lookback: int = 20
    target_volatility: float = 0.12
    max_weight: float = 0.95
    dead_band: float = 0.0
    source: str = "fallback_vol_targeted_momentum"


def fallback_strategy_spec() -> AdaptedStrategySpec:
    return AdaptedStrategySpec(name="fallback_vol_targeted_momentum")


def load_approved_strategies(path: str | Path = DEFAULT_APPROVED_PATH) -> list[AdaptedStrategySpec]:
    """Consume auditor-approved strategies, falling back when missing or empty."""
    path = Path(path)
    if not path.exists():
        return [fallback_strategy_spec()]
    payload = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(payload, list):
        raw_items = payload
    else:
        raw_items = payload.get("approved_strategies", [])
    specs: list[AdaptedStrategySpec] = []
    for i, item in enumerate(raw_items):
        if not isinstance(item, dict):
            continue
        params = item.get("parameters", item)
        specs.append(
            AdaptedStrategySpec(
                name=str(item.get("name") or item.get("strategy") or f"approved_{i}"),
                symbol=str(params.get("symbol", "LOOP")),
                venue=str(params.get("venue", "SIM")),
                lookback=int(params.get("lookback", 20)),
                volatility_lookback=int(params.get("volatility_lookback", params.get("vol_lookback", 20))),
                target_volatility=float(params.get("target_volatility", 0.12)),
                max_weight=float(params.get("max_weight", 0.95)),
                dead_band=float(params.get("dead_band", 0.0)),
                source="approved_strategies.json",
            )
        )
    return specs or [fallback_strategy_spec()]


class VolTargetMomentumConfig(StrategyConfig):
    """Nautilus v2 Python strategy config with custom execution parameters."""

    CUSTOM_KEYS = {
        "instrument_id",
        "bar_type",
        "lookback",
        "volatility_lookback",
        "target_volatility",
        "max_weight",
        "dead_band",
        "cash_buffer_pct",
        "risk_audit_path",
        "risk_max_position_qty",
        "risk_max_gross_leverage",
        "risk_max_daily_turnover",
        "risk_max_daily_loss_pct",
    }

    def __new__(cls, *args: Any, **kwargs: Any) -> Self:
        for key in cls.CUSTOM_KEYS:
            kwargs.pop(key, None)
        return super().__new__(cls, *args, **kwargs)

    def __init__(
        self,
        instrument_id: str | InstrumentId = "LOOP.SIM",
        bar_type: str | BarType = "LOOP.SIM-1-DAY-LAST-EXTERNAL",
        lookback: int = 20,
        volatility_lookback: int = 20,
        target_volatility: float = 0.12,
        max_weight: float = 0.95,
        dead_band: float = 0.0,
        cash_buffer_pct: float = 0.01,
        risk_audit_path: str = "",
        risk_max_position_qty: int = 2_000,
        risk_max_gross_leverage: float = 1.0,
        risk_max_daily_turnover: float = 1.0,
        risk_max_daily_loss_pct: float = 0.03,
        **_base_kwargs: Any,
    ) -> None:
        super().__init__()
        self.instrument_id = instrument_id if isinstance(instrument_id, InstrumentId) else InstrumentId.from_str(str(instrument_id))
        self.bar_type = bar_type if isinstance(bar_type, BarType) else BarType.from_str(str(bar_type))
        self.lookback = int(lookback)
        self.volatility_lookback = int(volatility_lookback)
        self.target_volatility = float(target_volatility)
        self.max_weight = float(max_weight)
        self.dead_band = float(dead_band)
        self.cash_buffer_pct = float(cash_buffer_pct)
        self.risk_audit_path = str(risk_audit_path)
        self.risk_max_position_qty = int(risk_max_position_qty)
        self.risk_max_gross_leverage = float(risk_max_gross_leverage)
        self.risk_max_daily_turnover = float(risk_max_daily_turnover)
        self.risk_max_daily_loss_pct = float(risk_max_daily_loss_pct)


class VolTargetMomentumStrategy(Strategy):
    """Deterministic long/cash volatility-targeted momentum adapter."""

    def __init__(self, config: VolTargetMomentumConfig) -> None:
        super().__init__(config)
        self.closes: list[float] = []
        self.equity_curve: list[dict[str, float | int]] = []
        self.fill_log: list[dict[str, float | int | str]] = []
        self._intended_position_qty = 0
        self.risk: RiskGuardrails | None = None

    def on_start(self) -> None:
        self.instrument_id = self.config.instrument_id
        self.bar_type = self.config.bar_type
        self.risk = RiskGuardrails(
            RiskLimits(
                max_position_qty=int(self.config.risk_max_position_qty),
                max_gross_leverage=float(self.config.risk_max_gross_leverage),
                max_daily_turnover=float(self.config.risk_max_daily_turnover),
                max_daily_loss_pct=float(self.config.risk_max_daily_loss_pct),
                paper_only=True,
            ),
            audit_path=self.config.risk_audit_path or None,
        )
        self.subscribe_bars(self.bar_type)

    def _equity(self) -> float:
        values = self.portfolio.equity(venue=self.instrument_id.venue)
        return float(sum(float(v) for v in values.values()))

    def _position_qty(self) -> float:
        return float(self.portfolio.net_position(self.instrument_id) or 0.0)

    def _target_weight(self) -> float | None:
        need = max(int(self.config.lookback), int(self.config.volatility_lookback)) + 2
        if len(self.closes) < need:
            return None
        close = self.closes[-1]
        momentum = close / self.closes[-int(self.config.lookback) - 1] - 1.0
        window = np.asarray(self.closes[-int(self.config.volatility_lookback) - 2 :], dtype=float)
        rets = np.diff(window) / window[:-1]
        vol = float(np.std(rets, ddof=1) * math.sqrt(TRADING_DAYS)) if len(rets) > 1 else 0.0
        if momentum <= 0.0 or vol <= 0.0:
            return 0.0
        return min(float(self.config.max_weight), float(self.config.target_volatility) / vol)

    def _submit_delta(self, bar: Bar, target_qty: int, reduce_only: bool = False) -> None:
        assert self.risk is not None
        current_qty = self._position_qty()
        diff = int(target_qty - self._intended_position_qty)
        if reduce_only:
            diff = -int(abs(current_qty))
        if diff == 0:
            return
        side = OrderSide.BUY if diff > 0 else OrderSide.SELL
        qty = abs(diff)
        price = float(bar.close)
        equity = self._equity()
        decision = self.risk.authorize_order(
            ts_ns=int(bar.ts_event),
            instrument_id=str(self.instrument_id),
            side="BUY" if diff > 0 else "SELL",
            quantity=qty,
            price=price,
            current_position_qty=current_qty,
            equity=equity,
            current_gross_exposure=abs(current_qty * price),
            reduce_only=reduce_only,
        )
        if not decision.allowed:
            return
        order = self.order_factory.market(
            instrument_id=self.instrument_id,
            order_side=side,
            quantity=Quantity.from_int(decision.quantity),
            reduce_only=reduce_only,
        )
        self.submit_order(order)
        signed = decision.quantity if diff > 0 else -decision.quantity
        if reduce_only:
            self._intended_position_qty = 0
        else:
            self._intended_position_qty += signed

    def on_bar(self, bar: Bar) -> None:
        try:
            self._on_bar_impl(bar)
        except Exception:
            import traceback
            traceback.print_exc()
            raise

    def _on_bar_impl(self, bar: Bar) -> None:
        if bar.bar_type != self.bar_type:
            return
        close = float(bar.close)
        self.closes.append(close)
        equity = self._equity()
        current_qty = self._position_qty()
        gross = abs(current_qty * close)
        assert self.risk is not None
        flatten = self.risk.update_market(int(bar.ts_event), equity=equity, gross_exposure=gross)
        self.equity_curve.append({"ts_event": int(bar.ts_event), "equity": equity})
        if flatten and abs(current_qty) > 0:
            self._submit_delta(bar, 0, reduce_only=True)
            return

        target_weight = self._target_weight()
        if target_weight is None:
            return
        current_weight = (current_qty * close / equity) if equity > 0 else 0.0
        if target_weight > 0.0 and abs(target_weight - current_weight) < float(self.config.dead_band):
            target_weight = current_weight
        effective_weight = target_weight * (1.0 - float(self.config.cash_buffer_pct))
        target_qty = int(math.floor((effective_weight * equity) / close)) if close > 0 else 0
        target_qty = max(0, target_qty)
        self._submit_delta(bar, target_qty)

    def on_order_filled(self, event) -> None:
        side = getattr(event.order_side, "name", str(event.order_side))
        qty = float(event.last_qty)
        px = float(event.last_px)
        self.fill_log.append(
            {
                "ts_event": int(event.ts_event),
                "instrument_id": str(event.instrument_id),
                "side": side,
                "quantity": qty,
                "price": px,
                "commission": float(event.commission),
            }
        )
        if self.risk is not None:
            self.risk.record_fill(int(event.ts_event), str(event.instrument_id), side, qty, px)

    def on_order_rejected(self, event) -> None:
        self._intended_position_qty = int(self._position_qty())

    def on_order_cancel_rejected(self, event) -> None:
        return


def config_from_spec(
    spec: AdaptedStrategySpec,
    dead_band: float | None = None,
    risk_audit_path: str = "",
    order_id_tag: str = "001",
) -> VolTargetMomentumConfig:
    instrument_id = f"{spec.symbol}.{spec.venue}"
    return VolTargetMomentumConfig(
        order_id_tag=order_id_tag,
        instrument_id=instrument_id,
        bar_type=f"{instrument_id}-1-DAY-LAST-EXTERNAL",
        lookback=spec.lookback,
        volatility_lookback=spec.volatility_lookback,
        target_volatility=spec.target_volatility,
        max_weight=spec.max_weight,
        dead_band=spec.dead_band if dead_band is None else dead_band,
        risk_audit_path=risk_audit_path,
        log_events=False,
        log_commands=False,
    )


def strategy_from_spec(
    spec: AdaptedStrategySpec,
    dead_band: float | None = None,
    risk_audit_path: str = "",
    order_id_tag: str = "001",
) -> VolTargetMomentumStrategy:
    return VolTargetMomentumStrategy(config_from_spec(spec, dead_band, risk_audit_path, order_id_tag))


def spec_to_dict(spec: AdaptedStrategySpec) -> dict[str, Any]:
    return asdict(spec)
