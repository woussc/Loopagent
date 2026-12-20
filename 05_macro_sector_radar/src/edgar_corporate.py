"""Corporate SEC EDGAR XBRL parser for Energy/Grid, BioPharma, and ad-hoc non-bank tickers."""
from __future__ import annotations

import os
from typing import Dict, List, Optional

import numpy as np
import pandas as pd
from edgar import Company, set_identity


def _latest_annual_fact(facts_df: pd.DataFrame, concepts: List[str]) -> Optional[float]:
    if facts_df is None or facts_df.empty or "concept" not in facts_df.columns:
        return None
    df = facts_df.copy()
    df["short_concept"] = df["concept"].astype(str).apply(lambda x: x.split(":", 1)[-1].split("_", 1)[-1])
    for c in concepts:
        sub = df[df["short_concept"] == c]
        if sub.empty:
            continue
        if "form" in sub.columns:
            ann = sub[sub["form"].isin(["10-K", "10-Q", "20-F"])]
            if not ann.empty:
                sub = ann
        val_col = "numeric_value" if "numeric_value" in sub.columns else "value"
        sub = sub.dropna(subset=[val_col])
        if sub.empty:
            continue
        date_col = "period_end" if "period_end" in sub.columns else "filing_date"
        if date_col in sub.columns:
            sub = sub.sort_values(date_col)
        try:
            return float(sub.iloc[-1][val_col])
        except Exception:
            continue
    return None


def parse_corporate_tickers(
    tickers: List[str],
    identity: Optional[str] = None,
) -> pd.DataFrame:
    """Extract Cash, Total Debt, Operating Cash Flow, and implied cash runway for corporate issuers."""
    set_identity(identity or os.getenv("EDGAR_IDENTITY", "LoopagentMacroRadar macro.radar@example.com"))
    rows: List[Dict] = []

    for ticker in tickers:
        try:
            comp = Company(ticker)
            facts = comp.get_facts()
            if hasattr(facts, "to_pandas"):
                facts_df = facts.to_pandas()
            elif hasattr(facts, "to_dataframe"):
                facts_df = facts.to_dataframe()
            else:
                facts_df = pd.DataFrame()

            cash = _latest_annual_fact(
                facts_df,
                [
                    "CashAndCashEquivalentsAtCarryingValue",
                    "CashCashEquivalentsAndShortTermInvestments",
                    "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents",
                    "Cash",
                ],
            )
            st_inv = _latest_annual_fact(
                facts_df,
                ["MarketableSecuritiesCurrent", "ShortTermInvestments", "AvailableForSaleSecuritiesDebtSecuritiesCurrent"],
            ) or 0.0
            total_cash = (cash or 0.0) + st_inv if cash is not None else np.nan

            lt_debt = _latest_annual_fact(
                facts_df,
                ["LongTermDebtNoncurrent", "LongTermDebt", "LongTermDebtAndCapitalLeaseObligations"],
            ) or 0.0
            st_debt = _latest_annual_fact(
                facts_df,
                ["LongTermDebtCurrent", "ShortTermBorrowings", "DebtCurrent"],
            ) or 0.0
            total_debt = lt_debt + st_debt

            ocf = _latest_annual_fact(facts_df, ["NetCashProvidedByUsedInOperatingActivities"])
            rev = _latest_annual_fact(
                facts_df,
                ["RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues", "SalesRevenueNet"],
            )

            runway_yrs = np.nan
            if pd.notna(total_cash) and ocf is not None and ocf < 0:
                runway_yrs = round(total_cash / abs(ocf), 2)

            net_debt_b = round((total_debt - total_cash) / 1e9, 2) if pd.notna(total_cash) else np.nan
            core_ok = pd.notna(total_cash) and ocf is not None

            rows.append({
                "ticker": ticker,
                "parser": "corporate",
                "cash_b": round(total_cash / 1e9, 2) if pd.notna(total_cash) else np.nan,
                "debt_b": round(total_debt / 1e9, 2),
                "net_debt_b": net_debt_b,
                "ocf_b": round(ocf / 1e9, 2) if ocf is not None else np.nan,
                "revenue_b": round(rev / 1e9, 2) if rev is not None else np.nan,
                "runway_yrs": runway_yrs,
                "core_ok": bool(core_ok),
                "status": "OK" if core_ok else "PARTIAL",
            })
        except Exception as exc:
            rows.append({
                "ticker": ticker,
                "parser": "corporate",
                "core_ok": False,
                "status": f"ERROR: {type(exc).__name__}",
            })

    return pd.DataFrame(rows)
