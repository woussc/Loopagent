"""Dedicated US Bank SEC EDGAR XBRL parser with hybrid 10-K CET1 footnote fallback.

Core solvency gate: Equity_Assets_% (100% deterministic from consolidated XBRL balance sheet).
Regulatory capital: CET1_% via XBRL companyfacts first, falling back to 10-K text regex
(excluding statutory minimums like 4.5%, 6.0%, 6.5%, 8.0%).
"""
from __future__ import annotations

import os
import re
import time
from typing import Dict, List, Optional

import pandas as pd
from edgar import Company, set_identity


def _clean_stmt(df: pd.DataFrame) -> tuple[pd.DataFrame, Optional[str]]:
    if df is None or df.empty:
        return pd.DataFrame(), None
    val_cols = [c for c in df.columns if re.match(r"^20\d{2}-\d{2}-\d{2}", str(c))]
    if not val_cols:
        return pd.DataFrame(), None
    latest_col = sorted(val_cols, reverse=True)[0]
    clean = df.copy()
    if "dimension" in clean.columns:
        clean = clean[clean["dimension"] != True]
    if "abstract" in clean.columns:
        clean = clean[clean["abstract"] != True]
    return clean, latest_col


def _pick_val(
    clean_df: pd.DataFrame,
    col: Optional[str],
    exact_concepts: List[str],
    label_patterns: List[str],
) -> Optional[float]:
    if clean_df.empty or col is None:
        return None
    if "concept" in clean_df.columns:
        stripped = clean_df["concept"].astype(str).str.split("_", n=1).str[-1]
        for ec in exact_concepts:
            m = clean_df[stripped == ec]
            if not m.empty:
                v = pd.to_numeric(m[col].iloc[0], errors="coerce")
                if pd.notna(v):
                    return float(v)
    if "label" in clean_df.columns:
        for pat in label_patterns:
            m = clean_df[
                clean_df["label"].astype(str).str.contains(pat, case=False, na=False, regex=True)
            ]
            if not m.empty:
                v = pd.to_numeric(m[col].iloc[0], errors="coerce")
                if pd.notna(v):
                    return float(v)
    return None


def _sum_borrowings(clean_df: pd.DataFrame, col: Optional[str]) -> float:
    if clean_df.empty or col is None:
        return 0.0
    borrowing_exact = {
        "FederalFundsPurchasedAndSecuritiesSoldUnderAgreementsToRepurchase",
        "ShortTermBorrowings",
        "OtherShortTermBorrowings",
        "FederalHomeLoanBankAdvancesLongTerm",
        "LongTermDebtAndCapitalLeaseObligationsIncludingCurrentMaturities",
        "LongTermDebtNoncurrent",
        "LongTermDebt",
        "OtherBorrowings",
        "SubordinatedDebt",
        "QualifyingDebt",
    }
    total = 0.0
    matched_indices = set()
    if "concept" in clean_df.columns:
        for idx, row in clean_df.iterrows():
            c_raw = str(row["concept"])
            c = c_raw.split("_", 1)[-1]
            lbl = str(row.get("label", "")).lower()
            if "unused" in c_raw.lower() or "total" in lbl or "deposit" in lbl:
                continue
            if "resell" in lbl or "federal funds sold" in lbl:
                continue
            if c in borrowing_exact or any(
                k in lbl for k in ["short-term borrow", "long-term debt", "other borrow", "fhlb", "qualifying debt"]
            ):
                v = pd.to_numeric(row[col], errors="coerce")
                if pd.notna(v) and v > 0 and idx not in matched_indices:
                    total += float(v)
                    matched_indices.add(idx)
    return total


def _extract_cet1_hybrid(company: Company) -> tuple[Optional[float], str]:
    """Try standardized XBRL CET1 tag first, then 10-K text regex fallback."""
    # 1. XBRL companyfacts
    try:
        facts = company.get_facts().to_pandas()
        if facts is not None and not facts.empty:
            c_str = facts["concept"].astype(str)
            mask = (
                c_str.str.contains("CommonEquityTierOne", case=False, na=False)
                & c_str.str.contains("Ratio|ToRiskWeightedAssets", case=False, na=False)
                & ~c_str.str.contains("Required|Minimum|Buffer|WellCapitalized", case=False, na=False)
            )
            sub = facts[mask].dropna(subset=["numeric_value"])
            if not sub.empty:
                sub = sub.sort_values("period_end", ascending=False)
                val = float(sub.iloc[0]["numeric_value"])
                pct = round(val * 100.0, 2) if 0.0 < val < 1.0 else round(val, 2)
                if 8.5 <= pct <= 25.0:
                    return pct, "XBRL"
    except Exception:
        pass

    # 2. Best-effort 10-K text footnote fallback (excludes statutory minimums <= 8.5%)
    try:
        filing = company.get_filings(form="10-K").latest()
        txt = filing.text() if filing else ""
        if txt:
            for m in re.finditer(
                r"(?:Common Equity Tier 1|CET1)(?:\s+capital)?\s+ratio.{0,140}",
                txt,
                re.IGNORECASE | re.DOTALL,
            ):
                snippet = re.sub(r"\s+", " ", m.group(0))
                if any(w in snippet.lower()[:60] for w in ["minimum", "well-capitalized", "required"]):
                    continue
                for num_s in re.findall(r"\b(1[0-9]\.\d{1,2}|2[0-4]\.\d{1,2}|9\.\d{1,2})\s*%", snippet):
                    val = float(num_s)
                    if 9.0 <= val <= 25.0:
                        return round(val, 2), "10K_TEXT"
    except Exception:
        pass

    return None, "NONE"


def parse_bank_tickers(
    tickers: List[str],
    identity: Optional[str] = None,
) -> pd.DataFrame:
    set_identity(identity or os.getenv("EDGAR_IDENTITY", "LoopagentMacroRadar macro.radar@example.com"))
    rows: List[Dict] = []

    for ticker in tickers:
        rec: Dict = {"Ticker": ticker, "Status": "OK", "Notes": ""}
        try:
            comp = Company(ticker)
            fin = comp.get_financials()
            bs_df = fin.balance_sheet().to_dataframe() if fin and fin.balance_sheet() else pd.DataFrame()
            inc_df = fin.income_statement().to_dataframe() if fin and fin.income_statement() else pd.DataFrame()

            bs, bs_dt = _clean_stmt(bs_df)
            inc, inc_dt = _clean_stmt(inc_df)
            rec["Period"] = bs_dt or inc_dt or "UNKNOWN"

            assets = _pick_val(bs, bs_dt, ["Assets"], [r"^Total assets$"])
            deposits = _pick_val(bs, bs_dt, ["Deposits"], [r"^Total deposits$", r"^Deposits\b"])
            net_loans = _pick_val(
                bs, bs_dt,
                [
                    "FinancingReceivableExcludingAccruedInterestAfterAllowanceForCreditLoss",
                    "LoansAndLeasesReceivableNetReportedAmount",
                    "LoansReceivableNet",
                ],
                [r"Loans.*net of allowance", r"Net loans held for investment", r"^Loans and leases, net"],
            )
            equity = _pick_val(
                bs, bs_dt,
                ["StockholdersEquity", "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"],
                [r"Total.*stockholders.*equity", r"^Total equity$"],
            )
            wholesale = _sum_borrowings(bs, bs_dt)

            int_exp = _pick_val(inc, inc_dt, ["InterestExpenseOperating", "InterestExpense"], [r"Total interest expense", r"^Interest expense$"])
            nii = _pick_val(inc, inc_dt, ["InterestIncomeExpenseNet"], [r"^Net interest income$"])
            non_int_inc = _pick_val(inc, inc_dt, ["NoninterestIncome"], [r"Noninterest (income|revenue)", r"Non-interest income"])
            pcl = _pick_val(inc, inc_dt, ["ProvisionForLoanLeaseAndOtherLosses", "ProvisionForCreditLosses", "ProvisionForLoanAndLeaseLosses"], [r"Provision.*credit losses", r"Provision for loan"])
            non_int_exp = _pick_val(inc, inc_dt, ["NoninterestExpense"], [r"Total noninterest expense", r"Total non-interest expense", r"^Noninterest expense$"])

            cet1, cet1_src = _extract_cet1_hybrid(comp)

            total_rev = (nii or 0.0) + (non_int_inc or 0.0)
            total_funding = (deposits or 0.0) + wholesale

            rec["Assets_$B"] = round(assets / 1e9, 1) if assets else None
            rec["Deposits_$B"] = round(deposits / 1e9, 1) if deposits else None
            rec["LDR_%"] = round((net_loans / deposits) * 100.0, 1) if (net_loans and deposits) else None
            rec["Wholesale_Fund_%"] = round((wholesale / total_funding) * 100.0, 1) if total_funding else None
            rec["Funding_Cost_%"] = round((int_exp / total_funding) * 100.0, 2) if (int_exp and total_funding) else None
            rec["NIM_Proxy_%"] = round((nii / assets) * 100.0, 2) if (nii and assets) else None
            rec["NII_Share_%"] = round((nii / total_rev) * 100.0, 1) if (nii and total_rev > 0) else None
            rec["PCL_bps"] = round((pcl / net_loans) * 10000.0, 0) if (pcl is not None and net_loans) else None
            rec["Efficiency_%"] = round((non_int_exp / total_rev) * 100.0, 1) if (non_int_exp and total_rev > 0) else None
            rec["Equity_Assets_%"] = round((equity / assets) * 100.0, 2) if (equity and assets) else None
            rec["CET1_%"] = cet1
            rec["CET1_Source"] = cet1_src

            missing = [k for k in ["Assets_$B", "Deposits_$B", "LDR_%", "NII_Share_%", "PCL_bps", "Efficiency_%"] if rec[k] is None]
            if missing:
                rec["Status"] = "PARTIAL"
                rec["Notes"] = f"Missing: {','.join(missing)}"
            else:
                rec["Notes"] = f"Core OK (CET1: {cet1_src})"
        except Exception as exc:
            rec["Status"] = "ERROR"
            rec["Notes"] = f"{type(exc).__name__}: {str(exc)[:100]}"
        rows.append(rec)
        time.sleep(0.2)

    return pd.DataFrame(rows)
