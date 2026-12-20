"""ASD-STE100 concise Markdown/HTML briefing builder and SMTP email dispatcher."""
from __future__ import annotations

import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import List, Optional

import pandas as pd

from .macro_ingest import MacroSnapshot


def render_markdown_briefing(
    snap: MacroSnapshot,
    stress_df: pd.DataFrame,
    bank_df: pd.DataFrame,
    corp_df: pd.DataFrame,
    focus_tickers: Optional[List[str]] = None,
) -> str:
    """Build a concise, scannable briefing following SHUAI's controlled-language style."""
    lines: List[str] = []
    status_tag = "TRIGGER FIRED" if snap.trigger_fired else "ROUTINE UPDATE"
    lines.append(f"# Loopagent Macro & Sector Radar — {status_tag}")
    lines.append(f"**Timestamp (UTC):** {snap.as_of_utc}")
    if focus_tickers:
        lines.append(f"**Focus Tickers:** {', '.join(focus_tickers)}")
    lines.append("")

    # 1. Macro prints & breaches
    lines.append("## 1. Macro Prints & Event Triggers (FACT)")
    if snap.breaches:
        for b in snap.breaches:
            lines.append(f"- **BREACH:** {b}")
    else:
        lines.append("- No threshold breaches since last snapshot.")

    lines.append("")
    lines.append("| Series | Latest | Date | Delta vs Prior |")
    lines.append("| :--- | :--- | :--- | :--- |")
    for key, info in snap.series.items():
        d = snap.deltas.get(key)
        unit = info.get("unit", "")
        if d is None:
            d_str = "—"
        elif unit == "pct":
            d_str = f"{d:+.1f} bps"
        else:
            d_str = f"{d:+.2f}%"
        val = info["value"]
        val_str = f"{val:.2f}%" if unit == "pct" else (f"{val:.1f} bps" if unit == "bps" else f"{val:.2f}")
        lines.append(f"| {key} | {val_str} | {info['date']} | {d_str} |")
    lines.append("")

    # 2. Contemporaneous Stress-Test Impact (No Lagging)
    lines.append("## 2. Contemporaneous Regime Stress Impact (36m OLS, No Lagging)")
    if not stress_df.empty:
        ok = stress_df[stress_df["status"] == "OK"].copy()
        if not ok.empty:
            lines.append("| Ticker | R2 | Hawkish Shock | Credit Shock | Dovish Shock |")
            lines.append("| :--- | :--- | :--- | :--- | :--- |")
            for _, r in ok.iterrows():
                lines.append(
                    f"| {r['ticker']} | {r['r2']:.2f} | "
                    f"{r.get('shock_hawkish_rate_shock_pct', float('nan')):+.1f}% | "
                    f"{r.get('shock_credit_widening_shock_pct', float('nan')):+.1f}% | "
                    f"{r.get('shock_dovish_easing_shock_pct', float('nan')):+.1f}% |"
                )
    else:
        lines.append("- Stress test skipped or no valid price history.")
    lines.append("")

    # 3. Bank Fundamentals
    if not bank_df.empty:
        lines.append("## 3. US Bank Funding & Solvency Snapshot (FY 10-K XBRL)")
        lines.append("| Bank | LDR | Funding / NIM | NII / Eff. | Eq-Assets / CET1 |")
        lines.append("| :--- | :--- | :--- | :--- | :--- |")
        for _, r in bank_df.iterrows():
            cet1 = f"{r['CET1_%']:.1f}%" if pd.notna(r.get("CET1_%")) else "N/A"
            ldr = f"{r['LDR_%']:.1f}%" if pd.notna(r.get("LDR_%")) else "N/A"
            fc = f"{r['Funding_Cost_%']:.2f}%" if pd.notna(r.get("Funding_Cost_%")) else "N/A"
            nim = f"{r['NIM_Proxy_%']:.2f}%" if pd.notna(r.get("NIM_Proxy_%")) else "N/A"
            nii = f"{r['NII_Share_%']:.1f}%" if pd.notna(r.get("NII_Share_%")) else "N/A"
            eff = f"{r['Efficiency_%']:.1f}%" if pd.notna(r.get("Efficiency_%")) else "N/A"
            eq = f"{r['Equity_Assets_%']:.2f}%" if pd.notna(r.get("Equity_Assets_%")) else "N/A"
            lines.append(f"| {r['Ticker']} | {ldr} | {fc} / {nim} | {nii} / {eff} | {eq} / {cet1} |")
        lines.append("")

    # 4. Corporate Fundamentals
    if not corp_df.empty:
        lines.append("## 4. Corporate Runway & Net Debt Snapshot (SEC XBRL)")
        lines.append("| Ticker | Cash ($B) | Debt ($B) | OCF ($B) | Runway (Yrs) |")
        lines.append("| :--- | :--- | :--- | :--- | :--- |")
        for _, r in corp_df.iterrows():
            cash = f"{r['cash_b']:.2f}" if pd.notna(r.get("cash_b")) else "N/A"
            debt = f"{r['debt_b']:.2f}" if pd.notna(r.get("debt_b")) else "N/A"
            ocf = f"{r['ocf_b']:.2f}" if pd.notna(r.get("ocf_b")) else "N/A"
            rw = f"{r['runway_yrs']:.1f}" if pd.notna(r.get("runway_yrs")) else "Self-funded"
            lines.append(f"| {r['ticker']} | {cash} | {debt} | {ocf} | {rw} |")
        lines.append("")

    return "\n".join(lines)


def send_email_briefing(subject: str, markdown_body: str) -> bool:
    """Send briefing via SMTP (non-fatal on error so GitHub snapshot commits never abort)."""
    host = (os.getenv("SMTP_HOST") or "smtp.gmail.com").strip()
    port_raw = (os.getenv("SMTP_PORT") or "587").strip()
    port = int(port_raw) if port_raw.isdigit() else 587
    user = (os.getenv("SMTP_USER") or "").strip()
    password = (os.getenv("SMTP_PASS") or "").replace(" ", "").strip()
    to_email = (os.getenv("BRIEFING_TO_EMAIL") or user).strip()

    if not user or not password or not to_email:
        print("SMTP credentials not configured; skipping email dispatch.")
        return False

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = user
    msg["To"] = to_email

    msg.attach(MIMEText(markdown_body, "plain", "utf-8"))
    html_body = (
        "<html><body style='font-family: -apple-system, BlinkMacSystemFont, Segoe UI, sans-serif; "
        "line-height: 1.5; max-width: 780px; margin: auto;'>"
        "<pre style='white-space: pre-wrap; font-family: ui-monospace, SFMono-Regular, Menlo, monospace;'>"
        f"{markdown_body}"
        "</pre></body></html>"
    )
    msg.attach(MIMEText(html_body, "html", "utf-8"))

    try:
        if port == 465:
            with smtplib.SMTP_SSL(host, port, timeout=30) as server:
                server.ehlo()
                server.login(user, password)
                server.sendmail(user, [to_email], msg.as_string())
        else:
            with smtplib.SMTP(host, port, timeout=30) as server:
                server.ehlo()
                server.starttls()
                server.ehlo()
                server.login(user, password)
                server.sendmail(user, [to_email], msg.as_string())
        print(f"Briefing email sent to {to_email}.")
        return True
    except Exception as exc:
        print(f"WARNING: Email dispatch failed ({type(exc).__name__}: {exc}). Snapshots will still commit.")
        return False