from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

PAPER_ONLY = True
Side = Literal["BUY", "SELL"]


@dataclass(frozen=True)
class RiskLimits:
    max_position_qty: int = 250
    max_gross_leverage: float = 1.0
    max_daily_turnover: float = 1.0
    max_daily_loss_pct: float = 0.03
    paper_only: bool = PAPER_ONLY


@dataclass
class RiskDecision:
    allowed: bool
    quantity: int
    reasons: list[str] = field(default_factory=list)
    halted: bool = False
    flatten_required: bool = False


class RiskGuardrails:
    """Controlled-autonomy risk wrapper with deterministic JSONL audit logging.

    The wrapper is intentionally execution-agnostic: strategies must ask before sending
    an order and must report fills/marks. It never routes live capital; ``paper_only``
    is a routing constraint, not a block on paper simulation orders.
    """

    def __init__(self, limits: RiskLimits | None = None, audit_path: str | Path | None = None) -> None:
        self.limits = limits or RiskLimits()
        self.audit_path = Path(audit_path) if audit_path else None
        self.halted = False
        self.halt_reason: str | None = None
        self._day: str | None = None
        self._day_start_equity: float | None = None
        self._turnover_notional = 0.0
        self._flatten_required = False
        self._previous_equity: float | None = None
        if self.audit_path:
            self.audit_path.parent.mkdir(parents=True, exist_ok=True)

    @property
    def turnover_notional(self) -> float:
        return self._turnover_notional

    @property
    def flatten_required(self) -> bool:
        return self._flatten_required

    def _date_key(self, ts_ns: int) -> str:
        return datetime.fromtimestamp(ts_ns / 1_000_000_000, tz=UTC).date().isoformat()

    def _roll_day(self, ts_ns: int, equity: float) -> None:
        day = self._date_key(ts_ns)
        if day != self._day:
            self._day = day
            # With daily bars the first print of a new day already embeds overnight PnL.
            # Use the prior observed equity as the daily baseline when available.
            self._day_start_equity = float(self._previous_equity if self._previous_equity is not None else equity)
            self._turnover_notional = 0.0
            self._log("day_roll", ts_ns=ts_ns, equity=equity, baseline_equity=self._day_start_equity)
        self._previous_equity = float(equity)

    def update_market(self, ts_ns: int, equity: float, gross_exposure: float = 0.0) -> bool:
        """Update daily-loss state; returns True when the strategy must flatten."""
        self._roll_day(ts_ns, equity)
        assert self._day_start_equity is not None
        if self._day_start_equity > 0:
            daily_return = equity / self._day_start_equity - 1.0
        else:
            daily_return = -1.0
        if not self.halted and daily_return <= -abs(self.limits.max_daily_loss_pct):
            self.halted = True
            self.halt_reason = "daily_loss_kill_switch"
            self._log(
                "kill_switch",
                ts_ns=ts_ns,
                equity=equity,
                day_start_equity=self._day_start_equity,
                daily_return=daily_return,
            )
        self._flatten_required = self.halted and gross_exposure > 0.0
        return self._flatten_required

    def authorize_order(
        self,
        ts_ns: int,
        instrument_id: str,
        side: Side,
        quantity: int,
        price: float,
        current_position_qty: float,
        equity: float,
        current_gross_exposure: float | None = None,
        reduce_only: bool = False,
    ) -> RiskDecision:
        """Authorize and size a paper order before submission."""
        if not self.limits.paper_only:
            raise RuntimeError("Live order routing is not implemented; PAPER_ONLY must remain true")
        self._roll_day(ts_ns, equity)
        reasons: list[str] = []
        qty = int(math.floor(quantity))
        side_sign = 1.0 if side == "BUY" else -1.0
        if qty <= 0:
            reasons.append("non_positive_quantity")
            qty = 0
        if price <= 0 or equity <= 0:
            reasons.append("invalid_price_or_equity")
            qty = 0

        reduces = abs(float(current_position_qty) + side_sign * qty) < abs(float(current_position_qty))
        if self.halted and not (reduce_only or reduces):
            reasons.append("halted_only_reduce_only")
            qty = 0

        if qty > 0:
            if qty > int(self.limits.max_position_qty):
                reasons.append("position_cap_adjusted")
            max_by_order = min(qty, int(self.limits.max_position_qty))
            signed_target = float(current_position_qty) + side_sign * max_by_order
            if abs(signed_target) > self.limits.max_position_qty:
                room = max(0.0, self.limits.max_position_qty - abs(float(current_position_qty)))
                if math.copysign(1, signed_target) != math.copysign(1, float(current_position_qty) or side_sign):
                    room = abs(float(current_position_qty)) + self.limits.max_position_qty
                max_by_order = min(max_by_order, int(math.floor(room)))
                if "position_cap_adjusted" not in reasons:
                    reasons.append("position_cap_adjusted")
            qty = max_by_order

        post_qty_for_risk = float(current_position_qty) + side_sign * qty
        risk_reducing = abs(post_qty_for_risk) <= abs(float(current_position_qty))

        if qty > 0 and not risk_reducing:
            position_notional = abs(float(current_position_qty) * price)
            gross = position_notional if current_gross_exposure is None else float(current_gross_exposure)
            other_gross = max(0.0, gross - position_notional)
            gross_budget = max(0.0, float(self.limits.max_gross_leverage) * equity - other_gross)
            max_abs_post_qty = math.floor(gross_budget / price) if price > 0 else 0
            post_qty = float(current_position_qty) + side_sign * qty
            if abs(post_qty) > max_abs_post_qty:
                if math.copysign(1, post_qty) == math.copysign(1, float(current_position_qty) or side_sign):
                    allowed_qty = max(0, int(max_abs_post_qty - abs(float(current_position_qty))))
                else:
                    allowed_qty = int(abs(float(current_position_qty)) + max_abs_post_qty)
                new_qty = min(qty, allowed_qty)
                if new_qty < qty:
                    reasons.append("gross_leverage_adjusted")
                qty = new_qty

        if qty > 0 and not risk_reducing:
            turnover_budget = max(0.0, float(self.limits.max_daily_turnover) * equity - self._turnover_notional)
            max_turnover_qty = int(math.floor(turnover_budget / price)) if price > 0 else 0
            if qty > max_turnover_qty:
                qty = max(0, max_turnover_qty)
                reasons.append("daily_turnover_adjusted")

        allowed = qty > 0
        if not allowed and not reasons:
            reasons.append("no_risk_budget")
        decision = RiskDecision(
            allowed=allowed,
            quantity=qty if allowed else 0,
            reasons=reasons,
            halted=self.halted,
            flatten_required=self._flatten_required,
        )
        self._log(
            "authorize_order",
            ts_ns=ts_ns,
            instrument_id=instrument_id,
            side=side,
            requested_quantity=int(quantity),
            decision=asdict(decision),
            price=price,
            equity=equity,
            current_position_qty=float(current_position_qty),
            reduce_only=reduce_only,
        )
        return decision

    def record_fill(self, ts_ns: int, instrument_id: str, side: Side, quantity: float, price: float) -> None:
        notional = abs(float(quantity) * float(price))
        self._turnover_notional += notional
        self._log(
            "fill",
            ts_ns=ts_ns,
            instrument_id=instrument_id,
            side=side,
            quantity=float(quantity),
            price=float(price),
            notional=notional,
            cumulative_turnover_notional=self._turnover_notional,
        )

    def _log(self, event: str, **payload: object) -> None:
        record = {
            "event": event,
            "paper_only": self.limits.paper_only,
            "limits": asdict(self.limits),
            **payload,
        }
        if self.audit_path:
            with self.audit_path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(record, sort_keys=True, default=str) + "\n")
