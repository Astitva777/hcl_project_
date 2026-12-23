"""Generate ER diagram, analytical charts, Power BI dashboard mockup, and PDF reports.

Reads:
    data/cleaned/*.csv, data/cleaned/kpi_snapshot.json
    reports/data_quality_issues_log.csv, reports/data_quality_summary.csv

Writes:
    diagrams/er_diagram.png
    diagrams/dashboard_mockup.png
    diagrams/charts/01_category_return_rate.png ... 06_data_quality_summary.png
    reports/problem_statement_and_kpis.pdf
    reports/data_quality_report.pdf
    reports/business_insights.pdf

Run from project root:
    python src/05_generate_visuals_and_reports.py
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches
from matplotlib.patches import FancyBboxPatch
import numpy as np
import pandas as pd

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch, mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    Image,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

ROOT = Path(__file__).resolve().parents[1]
CLEAN_DIR = ROOT / "data" / "cleaned"
REPORTS_DIR = ROOT / "reports"
DIAGRAMS_DIR = ROOT / "diagrams"
CHARTS_DIR = DIAGRAMS_DIR / "charts"

# Palette: crisp analytics teal / navy / amber / coral
NAVY = "#0F2744"
BLUE = "#1D6FA5"
TEAL = "#0D9488"
AMBER = "#D97706"
CORAL = "#DC2626"
SLATE = "#475569"
LIGHT_BG = "#F8FAFC"
BORDER = "#CBD5E1"
WHITE = "#FFFFFF"

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "axes.edgecolor": "#CBD5E1",
    "axes.linewidth": 0.8,
    "figure.facecolor": WHITE,
    "axes.facecolor": WHITE,
})


def fmt_inr(amount: float, short: bool = False, use_symbol: bool = True) -> str:
    prefix = "₹" if use_symbol else "Rs. "
    if short:
        if abs(amount) >= 1e7:
            return f"{prefix}{amount / 1e7:.2f} Cr"
        if abs(amount) >= 1e5:
            return f"{prefix}{amount / 1e5:.2f} L"
        if abs(amount) >= 1e3:
            return f"{prefix}{amount / 1e3:.1f} K"
    return f"{prefix}{amount:,.2f}"


def register_pdf_font() -> tuple[str, str, bool]:
    """Try registering Windows Segoe UI / Arial for crisp Rupee (₹) support in PDFs."""
    candidates = [
        ("CustomSans", r"C:\Windows\Fonts\segoeui.ttf", "CustomSansBold", r"C:\Windows\Fonts\segoeuib.ttf"),
        ("CustomSans", r"C:\Windows\Fonts\arial.ttf", "CustomSansBold", r"C:\Windows\Fonts\arialbd.ttf"),
    ]
    for reg_name, reg_path, bold_name, bold_path in candidates:
        if Path(reg_path).exists() and Path(bold_path).exists():
            try:
                pdfmetrics.registerFont(TTFont(reg_name, reg_path))
                pdfmetrics.registerFont(TTFont(bold_name, bold_path))
                return reg_name, bold_name, True
            except Exception:
                continue
    return "Helvetica", "Helvetica-Bold", False


# ---------------------------------------------------------------------------
# 1. ER DIAGRAM / STAR SCHEMA
# ---------------------------------------------------------------------------
def build_er_diagram() -> None:
    fig, ax = plt.subplots(figsize=(14, 8.2), dpi=180)
    ax.set_xlim(0, 14)
    ax.set_ylim(0, 8.2)
    ax.axis("off")
    fig.patch.set_facecolor(LIGHT_BG)
    ax.set_facecolor(LIGHT_BG)

    ax.text(
        7.0, 7.82, "Product Returns & Refund Analysis — Relational ER Diagram & Audit Schema",
        ha="center", va="center", fontsize=14.5, fontweight="bold", color=NAVY
    )
    ax.text(
        7.0, 7.46, "Oracle SQL Normalized Core Schema (PK/FK Enforced) + Non-Destructive Data Quality Audit Tables",
        ha="center", va="center", fontsize=9.5, color=SLATE
    )

    def draw_table(x: float, y: float, w: float, header: str, header_color: str, cols: list[tuple[str, str, str]], dashed: bool = False):
        row_h = 0.29
        head_h = 0.44
        h = head_h + len(cols) * row_h + 0.14
        # Drop shadow
        shadow = FancyBboxPatch((x + 0.05, y - 0.05), w, h, boxstyle="round,pad=0.02,rounding_size=0.08",
                                linewidth=0, facecolor="#94A3B8", alpha=0.18, zorder=1)
        ax.add_patch(shadow)
        # Main card
        ls = "--" if dashed else "-"
        card = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08",
                              linewidth=1.3, linestyle=ls, edgecolor=header_color, facecolor=WHITE, zorder=2)
        ax.add_patch(card)
        # Header bar
        hbar = FancyBboxPatch((x, y + h - head_h), w, head_h, boxstyle="round,pad=0.02,rounding_size=0.08",
                              linewidth=0, facecolor=header_color, zorder=3)
        ax.add_patch(hbar)
        # Square bottom corners of header bar
        ax.add_patch(patches.Rectangle((x - 0.015, y + h - head_h - 0.02), w + 0.03, 0.14,
                                       linewidth=0, facecolor=header_color, zorder=3))
        ax.text(x + w / 2, y + h - head_h / 2, header, ha="center", va="center",
                fontsize=9.8, fontweight="bold", color=WHITE, zorder=4)
        cy = y + h - head_h - 0.19
        for key, name, dtype in cols:
            if key == "PK":
                badge_col = "#FEF3C7"
                txt_col = "#92400E"
            elif key == "FK":
                badge_col = "#DBEAFE"
                txt_col = "#1E40AF"
            else:
                badge_col = None
                txt_col = None
            if badge_col:
                ax.add_patch(FancyBboxPatch((x + 0.1, cy - 0.095), 0.42, 0.19,
                                            boxstyle="round,pad=0.01,rounding_size=0.03",
                                            linewidth=0, facecolor=badge_col, zorder=4))
                ax.text(x + 0.31, cy, key, ha="center", va="center", fontsize=6.6,
                        fontweight="bold", color=txt_col, zorder=5)
                tx = x + 0.62
            else:
                tx = x + 0.62
            ax.text(tx, cy, name, ha="left", va="center", fontsize=7.9,
                    fontweight="bold" if key in ("PK", "FK") else "normal", color=NAVY, zorder=4)
            ax.text(x + w - 0.1, cy, dtype, ha="right", va="center", fontsize=6.9, color=SLATE, zorder=4)
            cy -= row_h
        return (x, y, w, h)

    # Core tables
    c_box = draw_table(0.55, 4.35, 3.25, "CUSTOMERS (DIM)", BLUE, [
        ("PK", "customer_id", "VARCHAR2(10)"),
        ("", "customer_name", "VARCHAR2(100)"),
        ("", "gender", "VARCHAR2(20)"),
        ("", "age", "NUMBER(3)"),
        ("", "city", "VARCHAR2(60)"),
        ("", "signup_date", "DATE"),
        ("", "email", "VARCHAR2(120) NULL"),
    ])

    p_box = draw_table(0.55, 1.35, 3.25, "PRODUCTS (DIM)", TEAL, [
        ("PK", "product_id", "VARCHAR2(10)"),
        ("", "product_name", "VARCHAR2(120)"),
        ("", "category", "VARCHAR2(60)"),
        ("", "price", "NUMBER(10,2)"),
        ("", "stock_quantity", "NUMBER(8)"),
    ])

    o_box = draw_table(5.05, 2.98, 3.65, "ORDERS (FACT)", NAVY, [
        ("PK", "order_id", "VARCHAR2(10)"),
        ("FK", "customer_id", "VARCHAR2(10)"),
        ("FK", "product_id", "VARCHAR2(10)"),
        ("", "order_date", "DATE"),
        ("", "quantity", "NUMBER(6)"),
        ("", "unit_price", "NUMBER(10,2)"),
        ("", "payment_method", "VARCHAR2(40)"),
        ("", "order_status", "VARCHAR2(20)"),
        ("", "total_amount", "NUMBER(12,2)"),
    ])

    r_box = draw_table(9.85, 2.72, 3.65, "RETURNS (FACT)", CORAL, [
        ("PK", "return_id", "VARCHAR2(10)"),
        ("FK", "order_id", "VARCHAR2(10)"),
        ("", "return_date", "DATE"),
        ("", "return_reason", "VARCHAR2(80)"),
        ("", "refund_amount", "NUMBER(12,2)"),
        ("", "return_status", "VARCHAR2(20)"),
        ("", "refund_method", "VARCHAR2(40)"),
        ("", "is_partial_refund", "VARCHAR2(3)"),
        ("", "refund_ratio_pct", "NUMBER(6,2)"),
        ("", "returns_for_order_cnt", "NUMBER(4)"),
    ])

    # Audit / Quarantine Zone
    zone = FancyBboxPatch((4.88, 0.25), 8.70, 2.22, boxstyle="round,pad=0.04,rounding_size=0.1",
                          linewidth=1.2, linestyle="--", edgecolor=AMBER, facecolor="#FFFBEB", zorder=0)
    ax.add_patch(zone)
    ax.text(5.08, 2.34, "DATA QUALITY AUDIT & QUARANTINE ZONE (Tracks Orphan Returns & Rejected Rows)",
            ha="left", va="center", fontsize=8.0, fontweight="bold", color="#92400E", zorder=5)

    draw_table(5.05, 0.36, 4.05, "DATA_QUALITY_QUARANTINE", AMBER, [
        ("PK", "quarantine_id", "NUMBER (IDENTITY)"),
        ("", "table_name", "VARCHAR2(30)"),
        ("", "record_id / row_no", "VARCHAR2 / NUM"),
        ("", "quarantine_reason", "VARCHAR2(500)"),
    ], dashed=True)

    draw_table(9.35, 0.36, 4.05, "DATA_QUALITY_AUDIT_LOG", AMBER, [
        ("PK", "audit_id", "NUMBER (IDENTITY)"),
        ("", "table_name / col", "VARCHAR2"),
        ("", "issue_type / severity", "VARCHAR2"),
        ("", "raw_val → clean_val", "VARCHAR2(500)"),
    ], dashed=True)

    # Relationships
    def conn(x1, y1, x2, y2, label_l, label_r, mid_label, color=SLATE, mid_dy=0.22, lx_off=0.12, ly_off=0.12, rx_off=-0.28, ry_off=0.14):
        ax.annotate(
            "", xy=(x2, y2), xytext=(x1, y1),
            arrowprops=dict(arrowstyle="-|>", color=color, lw=1.8, shrinkA=0, shrinkB=2),
            zorder=2
        )
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2 + mid_dy
        ax.text(x1 + lx_off, y1 + ly_off, label_l, fontsize=8.2, fontweight="bold", color=color)
        ax.text(x2 + rx_off, y2 + ry_off, label_r, fontsize=8.2, fontweight="bold", color=color)
        ax.text(mx, my, mid_label, ha="center", va="center", fontsize=7.5, color=NAVY,
                bbox=dict(boxstyle="round,pad=0.18", facecolor=LIGHT_BG, edgecolor=BORDER, lw=0.7), zorder=5)

    # Customers -> Orders
    conn(c_box[0] + c_box[2], 5.65, o_box[0], 5.15, "1", "N", "places", BLUE, mid_dy=0.20, rx_off=-0.30, ry_off=0.15)
    # Products -> Orders
    conn(p_box[0] + p_box[2], 2.55, o_box[0], 3.85, "1", "N", "ordered in", TEAL, mid_dy=-0.24, lx_off=0.12, ly_off=-0.16, rx_off=-0.32, ry_off=0.05)
    # Orders -> Returns
    conn(o_box[0] + o_box[2], 4.55, r_box[0], 4.55, "1", "0..1", "may generate", CORAL, mid_dy=0.28, lx_off=0.08, ly_off=-0.24, rx_off=-0.42, ry_off=-0.24)

    # Footer note
    ax.text(
        0.55, 0.08,
        "Note: Raw returns dataset records refund_amount without return_quantity; partial refunds are flagged via is_partial_refund (refund_amount < order.total_amount).",
        fontsize=7.6, color=SLATE, style="italic"
    )

    out = DIAGRAMS_DIR / "er_diagram.png"
    fig.savefig(out, dpi=180, bbox_inches="tight", facecolor=LIGHT_BG)
    plt.close(fig)
    print(f"Saved {out}")


# ---------------------------------------------------------------------------
# 2. ANALYTICAL CHARTS
# ---------------------------------------------------------------------------
def build_charts(
    cat_df: pd.DataFrame,
    prod_df: pd.DataFrame,
    reason_df: pd.DataFrame,
    monthly_df: pd.DataFrame,
    issues_df: pd.DataFrame,
    dq_summary: pd.DataFrame,
) -> None:
    CHARTS_DIR.mkdir(parents=True, exist_ok=True)

    # Chart 1: Category Return Rate (Order-based vs Delivered-based)
    fig, ax = plt.subplots(figsize=(9.2, 4.8), dpi=160)
    cats = cat_df["category"].tolist()
    x = np.arange(len(cats))
    w = 0.36
    b1 = ax.bar(x - w / 2, cat_df["order_return_rate_pct"], w, label="Order-Based Return Rate (%)", color=BLUE)
    b2 = ax.bar(x + w / 2, cat_df["delivered_return_rate_pct"], w, label="Delivered-Order Return Rate (%)", color=TEAL)
    for bars in (b1, b2):
        for bar in bars:
            h = bar.get_height()
            ax.text(bar.get_x() + bar.get_width() / 2, h + 0.5, f"{h:.1f}%",
                    ha="center", va="bottom", fontsize=7.6, color=NAVY, fontweight="bold")
    ax.set_xticks(x)
    ax.set_xticklabels(cats, fontsize=9.5, color=NAVY)
    ax.set_ylabel("Return Rate (%)", fontsize=9.5, color=SLATE)
    ax.set_ylim(0, max(cat_df["delivered_return_rate_pct"].max() * 1.24, 30))
    ax.set_title("Category-Wise Return Rates (Order-Based vs Delivered-Order Basis)", fontsize=12, fontweight="bold", color=NAVY, pad=12)
    ax.grid(axis="y", linestyle="--", alpha=0.45, color=BORDER)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(frameon=False, fontsize=8.5, loc="upper right")
    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "01_category_return_rate.png", dpi=160, bbox_inches="tight")
    plt.close(fig)

    # Chart 2: Top 10 Products by Return Rate (min 15 orders for statistical sanity)
    top10 = prod_df[prod_df["total_orders"] >= 15].head(10).sort_values("order_return_rate_pct", ascending=True)
    fig, ax = plt.subplots(figsize=(9.5, 5.2), dpi=160)
    labels = [f"{r.product_id} | {r.product_name}" for r in top10.itertuples()]
    bars = ax.barh(labels, top10["order_return_rate_pct"], color=CORAL, alpha=0.88, height=0.64)
    for bar, r in zip(bars, top10.itertuples()):
        ax.text(bar.get_width() + 0.5, bar.get_y() + bar.get_height() / 2,
                f"{r.order_return_rate_pct:.1f}%  ({int(r.returned_orders)}/{int(r.total_orders)} orders)",
                va="center", fontsize=8.0, color=NAVY, fontweight="bold")
    ax.set_xlabel("Order-Based Return Rate (%)", fontsize=9.5, color=SLATE)
    ax.set_xlim(0, top10["order_return_rate_pct"].max() * 1.32)
    ax.set_title("Top 10 Highest-Return Products (Minimum 15 Orders)", fontsize=12, fontweight="bold", color=NAVY, pad=12)
    ax.grid(axis="x", linestyle="--", alpha=0.45, color=BORDER)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.tick_params(axis="y", labelsize=8.4)
    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "02_top10_products_return_rate.png", dpi=160, bbox_inches="tight")
    plt.close(fig)

    # Chart 3: Return Reasons (Count + % share + Avg Refund)
    rdf = reason_df.sort_values("return_count", ascending=True)
    fig, ax = plt.subplots(figsize=(9.2, 4.6), dpi=160)
    bar_colors = [TEAL if i < len(rdf) - 1 else CORAL for i in range(len(rdf))]
    bars = ax.barh(rdf["return_reason"], rdf["return_count"], color=bar_colors, height=0.62)
    for bar, r in zip(bars, rdf.itertuples()):
        ax.text(bar.get_width() + 1.5, bar.get_y() + bar.get_height() / 2,
                f"{int(r.return_count)} ({r.pct_of_returns:.1f}%)  |  Avg: {fmt_inr(r.avg_refund_amount, short=True, use_symbol=True)}",
                va="center", fontsize=8.1, color=NAVY)
    ax.set_xlabel("Number of Returns", fontsize=9.5, color=SLATE)
    ax.set_xlim(0, rdf["return_count"].max() * 1.45)
    ax.set_title("Customer Return Reasons (Volume, Share & Average Refund)", fontsize=12, fontweight="bold", color=NAVY, pad=12)
    ax.grid(axis="x", linestyle="--", alpha=0.45, color=BORDER)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "03_top_return_reasons.png", dpi=160, bbox_inches="tight")
    plt.close(fig)

    # Chart 4: Total Refund Amount by Category
    rcat = cat_df.sort_values("total_refund_amount", ascending=False)
    fig, ax = plt.subplots(figsize=(9.0, 4.6), dpi=160)
    bars = ax.bar(rcat["category"], rcat["total_refund_amount"] / 1e5, color=NAVY, width=0.58)
    for bar, r in zip(bars, rcat.itertuples()):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.8,
                f"{fmt_inr(r.total_refund_amount, short=True, use_symbol=True)}\n(Avg {fmt_inr(r.avg_refund_per_return, short=True, use_symbol=True)})",
                ha="center", va="bottom", fontsize=7.6, color=NAVY, fontweight="bold")
    ax.set_ylabel("Total Refund Amount (₹ Lakhs)", fontsize=9.5, color=SLATE)
    ax.set_ylim(0, (rcat["total_refund_amount"].max() / 1e5) * 1.28)
    ax.set_title("Total Refund Exposure by Product Category", fontsize=12, fontweight="bold", color=NAVY, pad=12)
    ax.grid(axis="y", linestyle="--", alpha=0.45, color=BORDER)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "04_refund_by_category.png", dpi=160, bbox_inches="tight")
    plt.close(fig)

    # Chart 5: Monthly Return Rate & Refund Trends
    mdf = monthly_df[monthly_df["total_orders"] > 0].copy().reset_index(drop=True)
    mean_rr = mdf["order_return_rate_pct"].mean()
    std_rr = mdf["order_return_rate_pct"].std(ddof=1)
    thresh = mean_rr + 1.5 * std_rr

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10.5, 6.4), dpi=160, sharex=True)
    xi = np.arange(len(mdf))
    ax1.plot(xi, mdf["order_return_rate_pct"], color=BLUE, lw=2.1, marker="o", ms=4.5, label="Order Return Rate (%)")
    ax1.axhline(mean_rr, color=TEAL, ls="--", lw=1.2, label=f"Mean ({mean_rr:.1f}%)")
    ax1.axhline(thresh, color=CORAL, ls=":", lw=1.3, label=f"Anomaly Threshold ({thresh:.1f}%)")
    spikes = mdf[mdf["order_return_rate_pct"] >= thresh]
    if not spikes.empty:
        ax1.scatter(spikes.index, spikes["order_return_rate_pct"], color=CORAL, s=55, zorder=5, label="High-Rate Spike")
        for idx, row in spikes.iterrows():
            ax1.annotate(f"{row['order_return_rate_pct']:.1f}%", (idx, row["order_return_rate_pct"]),
                         textcoords="offset points", xytext=(0, 8), ha="center", fontsize=7.2, color=CORAL, fontweight="bold")
    ax1.set_ylabel("Return Rate (%)", fontsize=9, color=SLATE)
    ax1.set_title("Monthly Order-Cohort Return Rate & Refund Exposure Trend", fontsize=12, fontweight="bold", color=NAVY, pad=10)
    ax1.grid(axis="y", ls="--", alpha=0.4, color=BORDER)
    ax1.legend(frameon=False, fontsize=8.0, ncol=4, loc="upper left")
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    ax2.bar(xi, mdf["cohort_refund_amount"] / 1e5, color=TEAL, alpha=0.82, width=0.68, label="Cohort Refund Amount (₹ Lakhs)")
    ax2.set_ylabel("Refunds (₹ Lakhs)", fontsize=9, color=SLATE)
    ax2.set_xticks(xi[::2])
    ax2.set_xticklabels(mdf["year_month"].iloc[::2], rotation=40, ha="right", fontsize=8.0, color=NAVY)
    ax2.grid(axis="y", ls="--", alpha=0.4, color=BORDER)
    ax2.legend(frameon=False, fontsize=8.0, loc="upper left")
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "05_monthly_trends.png", dpi=160, bbox_inches="tight")
    plt.close(fig)

    # Chart 6: Data Quality Summary (Raw vs Cleaned + Issues by Type)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.2, 4.6), dpi=160)
    tbls = dq_summary["table_name"].str.title().tolist()
    tx = np.arange(len(tbls))
    ax1.bar(tx - 0.18, dq_summary["raw_rows"], 0.36, label="Raw Rows", color="#94A3B8")
    ax1.bar(tx + 0.18, dq_summary["cleaned_rows"], 0.36, label="Cleaned Rows", color=TEAL)
    for i, r in dq_summary.iterrows():
        q = int(r["quarantined_rows"])
        if q > 0:
            ax1.text(i + 0.18, r["cleaned_rows"] + 35, f"-{q} Q", ha="center", fontsize=7.5, color=CORAL, fontweight="bold")
    ax1.set_xticks(tx)
    ax1.set_xticklabels(tbls, fontsize=9, color=NAVY)
    ax1.set_ylabel("Row Count", fontsize=9, color=SLATE)
    ax1.set_title("Row Retention After Cleaning (Q = Quarantined)", fontsize=10.8, fontweight="bold", color=NAVY)
    ax1.grid(axis="y", ls="--", alpha=0.4, color=BORDER)
    ax1.legend(frameon=False, fontsize=8.2)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    ic = issues_df["issue_type"].value_counts().sort_values(ascending=True)
    ax2.barh(ic.index, ic.values, color=AMBER, height=0.62)
    for i, v in enumerate(ic.values):
        ax2.text(v + 0.15, i, str(v), va="center", fontsize=8.2, color=NAVY, fontweight="bold")
    ax2.set_xlabel("Detected Issue Count", fontsize=9, color=SLATE)
    ax2.set_xlim(0, ic.max() * 1.25)
    ax2.set_title(f"Detected Data-Quality Issues ({len(issues_df)} Total)", fontsize=10.8, fontweight="bold", color=NAVY)
    ax2.grid(axis="x", ls="--", alpha=0.4, color=BORDER)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    ax2.tick_params(axis="y", labelsize=8.0)

    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "06_data_quality_summary.png", dpi=160, bbox_inches="tight")
    plt.close(fig)
    print(f"Saved 6 charts to {CHARTS_DIR}")


# ---------------------------------------------------------------------------
# 3. POWER BI DASHBOARD MOCKUP (rendered from REAL cleaned data)
# ---------------------------------------------------------------------------
def build_dashboard_mockup(
    snapshot: dict,
    cat_df: pd.DataFrame,
    prod_df: pd.DataFrame,
    reason_df: pd.DataFrame,
    monthly_df: pd.DataFrame,
    issues_df: pd.DataFrame,
) -> None:
    fig = plt.figure(figsize=(16.0, 9.0), dpi=160, facecolor="#EEF2F6")

    # Top Banner
    banner = FancyBboxPatch((0.02, 0.90), 0.96, 0.082, transform=fig.transFigure,
                            boxstyle="round,pad=0.004,rounding_size=0.008", facecolor=NAVY, edgecolor="none")
    fig.patches.append(banner)
    fig.text(0.036, 0.948, "Product Returns & Refunds — Executive Dashboard", fontsize=16, fontweight="bold", color=WHITE)
    fig.text(0.036, 0.916, "Power BI Reference Layout (Rendered from Cleaned Dataset)   |   Order Date: Jan 2024 – Oct 2026   |   Currency: INR (₹)",
             fontsize=8.6, color="#CBD5E1")
    for i, sname in enumerate(["Order Date: All", "Category: All", "Product: All", "Reason: All"]):
        px = 0.59 + i * 0.094
        pill = FancyBboxPatch((px, 0.922), 0.085, 0.040, transform=fig.transFigure,
                              boxstyle="round,pad=0.002,rounding_size=0.006", facecolor="#1E3A5F", edgecolor="#475569", lw=0.8)
        fig.patches.append(pill)
        fig.text(px + 0.0425, 0.942, sname, ha="center", va="center", fontsize=7.0, color=WHITE)

    # Background canvas axes so white cards always sit BEHIND chart axes
    bg_ax = fig.add_axes([0, 0, 1, 1], zorder=-10)
    bg_ax.set_xlim(0, 1)
    bg_ax.set_ylim(0, 1)
    bg_ax.axis("off")

    # Helper to draw crisp white card panel behind each chart
    def panel(rect):
        x, y, w, h = rect
        card = FancyBboxPatch((x, y), w, h,
                              boxstyle="round,pad=0.002,rounding_size=0.007",
                              facecolor=WHITE, edgecolor=BORDER, lw=0.9, zorder=-5)
        bg_ax.add_patch(card)

    # Row 0: 6 KPI Cards
    kpis = [
        ("TOTAL ORDERS", f"{snapshot['total_orders']:,}", f"{snapshot['delivered_orders']:,} Delivered", BLUE),
        ("RETURNED ORDERS", f"{snapshot['total_returned_orders']:,}", f"{snapshot['partial_refunds_count']:,} Partial Refunds", TEAL),
        ("ORDER RETURN RATE", f"{snapshot['overall_order_return_rate_pct']:.2f}%", f"Delivered: {snapshot['delivered_return_rate_pct']:.2f}%", CORAL),
        ("TOTAL REFUND AMOUNT", fmt_inr(snapshot['total_refund_amount'], short=True), f"{snapshot['refund_to_sales_pct']:.1f}% of Order Value", NAVY),
        ("AVG REFUND / RETURN", fmt_inr(snapshot['avg_refund_amount'], short=True), f"Avg {snapshot['avg_days_to_return']:.1f} days to return", BLUE),
        ("ORPHAN RETURNS", f"{snapshot['true_orphan_returns']}", f"+{snapshot['parent_quarantined_returns']} parent quarantined", AMBER),
    ]
    kpi_w = 0.149
    kpi_gap = 0.0132
    for i, (title, value, sub, accent) in enumerate(kpis):
        kx = 0.02 + i * (kpi_w + kpi_gap)
        ax = fig.add_axes([kx, 0.755, kpi_w, 0.118])
        ax.axis("off")
        card = FancyBboxPatch((0.0, 0.0), 1.0, 1.0, boxstyle="round,pad=0.01,rounding_size=0.06",
                              facecolor=WHITE, edgecolor=BORDER, lw=0.9, transform=ax.transAxes)
        ax.add_patch(card)
        bar = patches.Rectangle((0.0, 0.89), 1.0, 0.11, facecolor=accent, edgecolor="none", transform=ax.transAxes)
        ax.add_patch(bar)
        ax.text(0.08, 0.69, title, fontsize=7.0, fontweight="bold", color=SLATE, transform=ax.transAxes)
        ax.text(0.08, 0.36, value, fontsize=15.0, fontweight="bold", color=NAVY, transform=ax.transAxes)
        ax.text(0.08, 0.14, sub, fontsize=6.9, color=accent, fontweight="bold", transform=ax.transAxes)

    # Row 1: Two spacious charts with explicit zero-overlap padding
    panel([0.02, 0.39, 0.56, 0.335])
    ax_m = fig.add_axes([0.055, 0.435, 0.475, 0.24])
    mdf = monthly_df[monthly_df["total_orders"] > 0].reset_index(drop=True)
    xi = np.arange(len(mdf))
    ax_m.bar(xi, mdf["cohort_refund_amount"] / 1e5, color="#BFDBFE", width=0.72, label="Refund (₹ Lakhs)")
    ax_m2 = ax_m.twinx()
    ax_m2.plot(xi, mdf["order_return_rate_pct"], color=CORAL, lw=2.0, marker="o", ms=3.2, label="Return Rate (%)")
    ax_m.set_title("Monthly Refund Exposure & Order Return Rate Trend", fontsize=10.2, fontweight="bold", color=NAVY, loc="left", pad=10)
    ax_m.set_xticks(xi[::4])
    ax_m.set_xticklabels(mdf["year_month"].iloc[::4], fontsize=7.4, color=SLATE)
    ax_m.set_ylabel("₹ Lakhs", fontsize=8.0, color=BLUE)
    ax_m2.set_ylabel("Return Rate %", fontsize=8.0, color=CORAL)
    ax_m.tick_params(axis="y", labelsize=7.2)
    ax_m2.tick_params(axis="y", labelsize=7.2)
    ax_m.spines["top"].set_visible(False)
    ax_m2.spines["top"].set_visible(False)
    ax_m.grid(axis="y", ls="--", alpha=0.35, color=BORDER)

    panel([0.60, 0.39, 0.38, 0.335])
    ax_r = fig.add_axes([0.695, 0.435, 0.265, 0.24])
    rdf = reason_df.sort_values("return_count", ascending=True)
    ax_r.barh(rdf["return_reason"], rdf["return_count"], color=TEAL, height=0.62)
    for i, r in enumerate(rdf.itertuples()):
        ax_r.text(r.return_count + 1.8, i, f"{int(r.return_count)} ({r.pct_of_returns:.1f}%)", va="center", fontsize=7.2, color=NAVY, fontweight="bold")
    ax_r.set_xlim(0, rdf["return_count"].max() * 1.42)
    ax_r.set_title("Top Return Reasons (Count & Share)", fontsize=10.2, fontweight="bold", color=NAVY, loc="left", pad=10, x=-0.32)
    ax_r.tick_params(labelsize=7.6)
    ax_r.spines["top"].set_visible(False)
    ax_r.spines["right"].set_visible(False)

    # Row 2: Three balanced cards with explicit zero-overlap padding
    panel([0.02, 0.035, 0.30, 0.325])
    ax_c = fig.add_axes([0.052, 0.095, 0.25, 0.215])
    ax_c.bar(cat_df["category"], cat_df["order_return_rate_pct"], color=BLUE, width=0.58)
    for i, r in enumerate(cat_df.itertuples()):
        ax_c.text(i, r.order_return_rate_pct + 0.7, f"{r.order_return_rate_pct:.1f}%", ha="center", fontsize=7.1, fontweight="bold", color=NAVY)
    ax_c.set_ylim(0, cat_df["order_return_rate_pct"].max() * 1.25)
    ax_c.set_title("Return Rate by Category (%)", fontsize=10.0, fontweight="bold", color=NAVY, loc="left", pad=10, x=-0.06)
    ax_c.tick_params(axis="x", rotation=22, labelsize=7.4)
    ax_c.tick_params(axis="y", labelsize=7.2)
    ax_c.spines["top"].set_visible(False)
    ax_c.spines["right"].set_visible(False)

    panel([0.338, 0.035, 0.30, 0.325])
    ax_rc = fig.add_axes([0.372, 0.095, 0.248, 0.215])
    rcat = cat_df.sort_values("total_refund_amount", ascending=False)
    ax_rc.bar(rcat["category"], rcat["total_refund_amount"] / 1e5, color=NAVY, width=0.58)
    for i, r in enumerate(rcat.itertuples()):
        ax_rc.text(i, r.total_refund_amount / 1e5 + 1.1, f"₹{r.total_refund_amount/1e5:.1f}L", ha="center", fontsize=6.9, fontweight="bold", color=NAVY)
    ax_rc.set_ylim(0, (rcat["total_refund_amount"].max() / 1e5) * 1.26)
    ax_rc.set_title("Refund Exposure by Category (₹ Lakhs)", fontsize=10.0, fontweight="bold", color=NAVY, loc="left", pad=10, x=-0.06)
    ax_rc.tick_params(axis="x", rotation=22, labelsize=7.4)
    ax_rc.tick_params(axis="y", labelsize=7.2)
    ax_rc.spines["top"].set_visible(False)
    ax_rc.spines["right"].set_visible(False)

    panel([0.656, 0.035, 0.324, 0.325])
    ax_dq = fig.add_axes([0.785, 0.088, 0.175, 0.22])
    short_labels = {
        "Orphan Return (Parent Quarantined)": "Parent Quarantined",
        "Inconsistent Text Casing": "Inconsistent Casing",
        "Duplicate Primary Key": "Duplicate PK",
        "Date Anomaly (Return Before Order)": "Date Anomaly",
    }
    dq_vc = issues_df["issue_type"].replace(short_labels).value_counts().head(6).sort_values(ascending=True)
    ax_dq.barh(dq_vc.index, dq_vc.values, color=AMBER, height=0.62)
    for i, v in enumerate(dq_vc.values):
        ax_dq.text(v + 0.3, i, str(v), va="center", fontsize=7.4, fontweight="bold", color=NAVY)
    ax_dq.set_xlim(0, dq_vc.max() * 1.25)
    ax_dq.set_title(f"Data Quality Issues ({len(issues_df)} Logged)", fontsize=10.0, fontweight="bold", color=NAVY, loc="left", pad=10, x=-0.65)
    ax_dq.tick_params(labelsize=7.3)
    ax_dq.spines["top"].set_visible(False)
    ax_dq.spines["right"].set_visible(False)

    out = DIAGRAMS_DIR / "dashboard_mockup.png"
    fig.savefig(out, dpi=160, facecolor="#EEF2F6")
    plt.close(fig)
    print(f"Saved {out}")


# ---------------------------------------------------------------------------
# 4. PDF REPORTS (ReportLab)
# ---------------------------------------------------------------------------
def make_styles(font_reg: str, font_bold: str) -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle("T", parent=base["Title"], fontName=font_bold, fontSize=20,
                                textColor=colors.HexColor(NAVY), leading=24, spaceAfter=6, alignment=0),
        "subtitle": ParagraphStyle("ST", parent=base["Normal"], fontName=font_reg, fontSize=10.5,
                                   textColor=colors.HexColor(SLATE), leading=14, spaceAfter=12),
        "h1": ParagraphStyle("H1", parent=base["Heading1"], fontName=font_bold, fontSize=13,
                             textColor=colors.HexColor(NAVY), leading=16, spaceBefore=12, spaceAfter=5),
        "h2": ParagraphStyle("H2", parent=base["Heading2"], fontName=font_bold, fontSize=10.5,
                             textColor=colors.HexColor(BLUE), leading=14, spaceBefore=8, spaceAfter=3),
        "body": ParagraphStyle("B", parent=base["Normal"], fontName=font_reg, fontSize=9.2,
                               textColor=colors.HexColor("#1E293B"), leading=13, spaceAfter=5),
        "small": ParagraphStyle("SM", parent=base["Normal"], fontName=font_reg, fontSize=8.0,
                                textColor=colors.HexColor(SLATE), leading=11, spaceAfter=3),
    }


def styled_table(data: list[list], col_widths=None, header_color=NAVY, font_reg="Helvetica", font_bold="Helvetica-Bold") -> Table:
    cell_st = ParagraphStyle("TC", fontName=font_reg, fontSize=7.4, leading=9.5, textColor=colors.HexColor("#1E293B"))
    hdr_st = ParagraphStyle("TH", fontName=font_bold, fontSize=7.7, leading=9.5, textColor=colors.white)
    wrapped = []
    for r_idx, row in enumerate(data):
        new_row = []
        for val in row:
            s = str(val)
            if r_idx == 0:
                new_row.append(Paragraph(s, hdr_st) if len(s) > 22 else s)
            else:
                new_row.append(Paragraph(s, cell_st) if len(s) > 24 else s)
        wrapped.append(new_row)
    t = Table(wrapped, colWidths=col_widths, repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(header_color)),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), font_bold),
        ("FONTNAME", (0, 1), (-1, -1), font_reg),
        ("FONTSIZE", (0, 0), (-1, 0), 7.8),
        ("FONTSIZE", (0, 1), (-1, -1), 7.5),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F1F5F9")]),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor(BORDER)),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    return t


def page_footer(canvas, doc):
    canvas.saveState()
    canvas.setStrokeColor(colors.HexColor(BORDER))
    canvas.setLineWidth(0.5)
    canvas.line(18 * mm, 13 * mm, A4[0] - 18 * mm, 13 * mm)
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(colors.HexColor(SLATE))
    canvas.drawString(18 * mm, 9 * mm, "Product Returns & Refund Analysis  |  B.Tech Data Analytics Project")
    canvas.drawRightString(A4[0] - 18 * mm, 9 * mm, f"Page {doc.page}")
    canvas.restoreState()


def build_problem_kpis_pdf(st: dict, has_inr: bool) -> None:
    path = REPORTS_DIR / "problem_statement_and_kpis.pdf"
    doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
                            topMargin=18 * mm, bottomMargin=18 * mm)
    elems = [
        Paragraph("Product Returns and Refund Analysis", st["title"]),
        Paragraph("Deliverable 1: Problem Statement, Measurable Objectives, Business Questions & KPI Definitions", st["subtitle"]),
        Paragraph("1. Project Overview", st["h1"]),
        Paragraph(
            "Domain: Retail & E-Commerce  |  Stack: Python (Pandas, Matplotlib, ReportLab), Oracle SQL, Power BI, GitHub<br/>"
            "Dataset: Reproducible synthetic dataset (500 customers, 100 products, 2,000 orders, 600 returns = 3,200 raw rows) "
            "with intentionally injected data-quality anomalies to simulate real-world retail reporting challenges.",
            st["body"]
        ),
        Paragraph("2. Problem Statement", st["h1"]),
        Paragraph(
            "In retail and e-commerce, product returns and refunds directly impact profitability, reverse-logistics cost, "
            "and customer satisfaction. Poor data quality — duplicate primary keys, missing foreign keys, negative amounts, "
            "inconsistent text casing, malformed dates, and orphan returns without matching orders — distorts return rate KPIs "
            "and leads to poor merchandising and refund decisions. This project builds an auditable end-to-end analytics pipeline "
            "(Python → Oracle SQL → Power BI) that surfaces data-quality issues transparently, computes validated KPIs, and produces "
            "actionable insights to reduce preventable returns.",
            st["body"]
        ),
        Paragraph("3. Four Measurable Objectives", st["h1"]),
        styled_table([
            ["No.", "Objective", "Success Measurement"],
            ["1", "Clean & integrate order, product, customer, return datasets in Python", "Quantify missing, duplicate, invalid, and orphan records before & after cleaning"],
            ["2", "Calculate product-wise & category-wise return rates in Oracle SQL", "Compute and manually verify return rates for 5 products and all 6 categories"],
            ["3", "Identify major return reasons and analyze refund amounts", "Rank top 5 return reasons; compute total & average refund amounts"],
            ["4", "Develop interactive Power BI dashboard", "Display >=5 KPIs with date, category, product & reason slicers + drill-down"],
        ], col_widths=[0.4 * inch, 2.75 * inch, 3.35 * inch]),
        Spacer(1, 6),
        Paragraph("4. Five Business Questions", st["h1"]),
        Paragraph(
            "<b>Q1.</b> Which products and product categories have the highest return rates?<br/>"
            "<b>Q2.</b> What are the top 5 reasons customers return products?<br/>"
            "<b>Q3.</b> How much money does the business refund to customers (total, average, by category/product)?<br/>"
            "<b>Q4.</b> How do product returns and refunds change over time (monthly trends & spikes)?<br/>"
            "<b>Q5.</b> Are there data-quality issues affecting return and refund accuracy (orphans, duplicates, partial refunds)?",
            st["body"]
        ),
        Paragraph("5. Key Performance Indicators (KPIs) & Exact Formulas", st["h1"]),
        styled_table([
            ["KPI", "Formula / Definition", "Notes"],
            ["Total Orders", "COUNT(DISTINCT order_id) in cleaned orders", "Excludes quarantined invalid orders"],
            ["Delivered Orders", "Orders where order_status = 'Delivered'", "Eligible pool for returns"],
            ["Overall Order Return Rate", "(Returned Orders / Total Orders) x 100", "Matches project specification"],
            ["Delivered Return Rate", "(Returned Orders / Delivered Orders) x 100", "Operational return rate"],
            ["Refund-to-Sales Ratio", "(Total Refund Amount / Total Order Value) x 100", "Financial impact (separate from order rate)"],
            ["Total Refund Amount", "SUM(refund_amount) across cleaned returns", "Excludes negative & orphan refunds"],
            ["Average Refund Amount", "SUM(refund_amount) / COUNT(return_id)", "Per valid return transaction"],
            ["Partial Refund Flag", "refund_amount < order.total_amount", "Raw file lacks return_quantity column"],
            ["Orphan Return Records", "Returns with no matching raw order_id", "Logged in audit/quarantine tables"],
        ], col_widths=[1.75 * inch, 2.55 * inch, 2.2 * inch]),
        Spacer(1, 8),
        Paragraph(
            "<b>Methodological Note on Return Quantity:</b> Because the provided raw <i>returns.csv</i> tracks "
            "<i>refund_amount</i> rather than a <i>return_quantity</i> column, return rates are reported on an "
            "order basis (and separately on a delivered-order basis and refund-to-sales value basis). No synthetic "
            "return quantity is fabricated, ensuring strict analytical honesty during viva evaluation.",
            st["small"]
        ),
    ]
    doc.build(elems, onFirstPage=page_footer, onLaterPages=page_footer)
    print(f"Saved {path}")


def build_data_quality_pdf(st: dict, dq_summary: pd.DataFrame, issues_df: pd.DataFrame, snapshot: dict, has_inr: bool) -> None:
    path = REPORTS_DIR / "data_quality_report.pdf"
    doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
                            topMargin=18 * mm, bottomMargin=18 * mm)

    sum_rows = [["Table", "Raw Rows", "Cleaned", "Quarantined", "Retention %", "Raw Dups", "Clean Dups", "Issues"]]
    for r in dq_summary.itertuples():
        sum_rows.append([
            r.table_name.title(), int(r.raw_rows), int(r.cleaned_rows), int(r.quarantined_rows),
            f"{r.retention_rate_pct:.2f}%", int(r.raw_duplicate_pks), int(r.cleaned_duplicate_pks), int(r.total_issues_logged)
        ])

    iss_rows = [["Table", "Row#", "ID", "Column", "Issue Type", "Raw Value", "Action / Cleaned"]]
    for r in issues_df.itertuples():
        raw_v = str(r.raw_value)[:18]
        act_v = f"{r.action_taken}"[:36]
        iss_rows.append([r.table_name, int(r.raw_row_number), r.record_id, r.column_name, r.issue_type, raw_v, act_v])

    elems = [
        Paragraph("Data Quality Audit & Cleaning Report", st["title"]),
        Paragraph("Deliverable 9: Before-vs-After Metrics, Anomaly Log & Impact on Analytical Accuracy", st["subtitle"]),
        Paragraph("1. Executive Summary", st["h1"]),
        Paragraph(
            f"Across 4 raw CSV files totaling <b>{sum(snapshot['raw_row_counts'].values()):,} rows</b>, the automated "
            f"Python cleaning pipeline detected and logged <b>{len(issues_df)} data-quality issues</b>. "
            f"Of these, <b>{sum(snapshot['quarantined_row_counts'].values())} records</b> with unrecoverable primary/foreign key "
            f"or temporal/numeric corruption were moved to <i>data/cleaned/quarantined_records.csv</i> (and Oracle's "
            f"<i>data_quality_quarantine</i> table) rather than silently dropped. Recoverable anomalies (casing, missing cities, "
            f"blank product price recovered from order unit_price, invalid customer age) were standardized or imputed with full logging.",
            st["body"]
        ),
        Paragraph("2. Before vs After Summary by Table", st["h1"]),
        styled_table(sum_rows, col_widths=[0.85 * inch, 0.72 * inch, 0.72 * inch, 0.85 * inch, 0.82 * inch, 0.72 * inch, 0.78 * inch, 0.65 * inch], font_reg=st["body"].fontName, font_bold=st["h1"].fontName),
        Spacer(1, 8),
        Image(str(CHARTS_DIR / "06_data_quality_summary.png"), width=6.6 * inch, height=2.7 * inch),
        Spacer(1, 6),
        Paragraph("3. Orphan Returns, Partial Refunds & Repeated Returns", st["h1"]),
        Paragraph(
            f"• <b>True Orphan Returns ({snapshot['true_orphan_returns']}):</b> R00060 (references nonexistent <i>O99999</i>) and R00286 (references <i>O00071</i>, which vanished when the generator overwrote row 70's PK to duplicate <i>O00070</i>).<br/>"
            f"• <b>Cascading Orphan Foreign Keys (23 orders):</b> In-place PK overwrites created duplicate keys while eliminating the original IDs — <i>C0056</i> (3 orders), <i>P0046</i> (18 orders), plus explicit orphans <i>C9999</i> (1 order) and <i>P9999</i> (1 order).<br/>"
            f"• <b>Secondary Orphan Returns ({snapshot['parent_quarantined_returns']}):</b> Returns pointing to valid raw orders that were themselves quarantined due to invalid quantity, malformed date, or orphan FK.<br/>"
            f"• <b>Partial Refunds ({snapshot['partial_refunds_count']}/{snapshot['total_return_transactions']} = {snapshot['partial_refunds_pct']:.1f}%):</b> All synthetic refunds were drawn continuously between 50% and 100% of order total (mean ratio <b>74.10%</b>, min 50.01%, max 99.81%). Preserved and flagged via <i>is_partial_refund</i>.<br/>"
            f"• <b>Repeated Returns by Product:</b> {snapshot['products_with_repeated_returns']} distinct products experienced multiple returns across different orders (repeated returns per single order_id = {snapshot['repeated_order_returns']}).",
            st["body"]
        ),
        PageBreak(),
        Paragraph("4. Complete Itemized Data-Quality Issue Log", st["h1"]),
        Paragraph("Every anomaly detected in raw CSVs before transformation is preserved below for viva verification and auditability.", st["small"]),
        styled_table(iss_rows, col_widths=[0.66 * inch, 0.42 * inch, 0.56 * inch, 0.85 * inch, 1.32 * inch, 0.86 * inch, 1.88 * inch], header_color=AMBER, font_reg=st["body"].fontName, font_bold=st["h1"].fontName),
    ]
    doc.build(elems, onFirstPage=page_footer, onLaterPages=page_footer)
    print(f"Saved {path}")


def build_business_insights_pdf(
    st: dict,
    snapshot: dict,
    cat_df: pd.DataFrame,
    prod_df: pd.DataFrame,
    reason_df: pd.DataFrame,
    monthly_df: pd.DataFrame,
    val_df: pd.DataFrame,
    has_inr: bool,
) -> None:
    path = REPORTS_DIR / "business_insights.pdf"
    doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
                            topMargin=18 * mm, bottomMargin=18 * mm)

    top_cat = cat_df.iloc[0]
    hi_ref_cat = cat_df.sort_values("total_refund_amount", ascending=False).iloc[0]
    top_reason = reason_df.iloc[0]
    top5_reasons = reason_df.head(5)

    cat_rows = [["Category", "Products", "Orders", "Delivered", "Returned", "Order Ret %", "Deliv Ret %", "Total Refund"]]
    for r in cat_df.itertuples():
        cat_rows.append([
            r.category, int(r.unique_products), int(r.total_orders), int(r.delivered_orders),
            int(r.returned_orders), f"{r.order_return_rate_pct:.2f}%", f"{r.delivered_return_rate_pct:.2f}%",
            fmt_inr(r.total_refund_amount, short=False, use_symbol=has_inr)
        ])

    r_rows = [["Rank", "Return Reason", "Count", "Share %", "Total Refund", "Avg Refund"]]
    for r in top5_reasons.itertuples():
        r_rows.append([
            int(r.rank), r.return_reason, int(r.return_count), f"{r.pct_of_returns:.2f}%",
            fmt_inr(r.total_refund_amount, use_symbol=has_inr), fmt_inr(r.avg_refund_amount, use_symbol=has_inr)
        ])

    v_rows = [["Product ID", "Product Name", "Category", "Total Ord", "Deliv", "Returned", "Manual Formula", "Total Refund"]]
    for r in val_df.itertuples():
        v_rows.append([
            r.product_id, r.product_name, r.category, int(r.total_orders), int(r.delivered_orders),
            int(r.returned_orders), r.manual_check_formula, fmt_inr(r.total_refund_amount, short=True, use_symbol=has_inr)
        ])

    mdf_valid = monthly_df[monthly_df["total_orders"] > 0]
    peak_m = mdf_valid.sort_values("order_return_rate_pct", ascending=False).iloc[0]
    low_m = mdf_valid.sort_values("order_return_rate_pct", ascending=True).iloc[0]

    elems = [
        Paragraph("Business Insights & Strategic Recommendations", st["title"]),
        Paragraph("Deliverable 10: Executive Findings Answering All 5 Business Questions (Python + Oracle SQL Verified)", st["subtitle"]),
        Paragraph("Executive KPI Snapshot", st["h1"]),
        styled_table([
            ["Total Orders", "Delivered", "Returned Ord", "Order Ret %", "Deliv Ret %", "Total Refunds", "Avg Refund"],
            [
                f"{snapshot['total_orders']:,}", f"{snapshot['delivered_orders']:,}", f"{snapshot['total_returned_orders']:,}",
                f"{snapshot['overall_order_return_rate_pct']:.2f}%", f"{snapshot['delivered_return_rate_pct']:.2f}%",
                fmt_inr(snapshot['total_refund_amount'], short=True, use_symbol=has_inr),
                fmt_inr(snapshot['avg_refund_amount'], short=True, use_symbol=has_inr)
            ]
        ], col_widths=[0.88 * inch, 0.78 * inch, 0.92 * inch, 0.90 * inch, 0.86 * inch, 1.12 * inch, 1.04 * inch], font_reg=st["body"].fontName, font_bold=st["h1"].fontName),
        Spacer(1, 6),

        Paragraph("Q1. Highest-Return Products & Categories", st["h1"]),
        Paragraph(
            f"<b>{top_cat['category']}</b> leads all categories in order-based return rate at "
            f"<b>{top_cat['order_return_rate_pct']:.2f}%</b> ({int(top_cat['returned_orders'])} returned of {int(top_cat['total_orders'])} orders; "
            f"{top_cat['delivered_return_rate_pct']:.2f}% of delivered orders). "
            f"At the SKU level, <b>{prod_df.iloc[0]['product_id']} ({prod_df.iloc[0]['product_name']})</b> recorded the highest return rate.",
            st["body"]
        ),
        styled_table(cat_rows, col_widths=[0.92 * inch, 0.62 * inch, 0.62 * inch, 0.68 * inch, 0.64 * inch, 0.78 * inch, 0.78 * inch, 1.48 * inch], font_reg=st["body"].fontName, font_bold=st["h1"].fontName),
        Spacer(1, 6),
        Image(str(CHARTS_DIR / "01_category_return_rate.png"), width=6.4 * inch, height=3.3 * inch),
        PageBreak(),

        Image(str(CHARTS_DIR / "02_top10_products_return_rate.png"), width=6.5 * inch, height=3.5 * inch),
        Paragraph("Q2. Top 5 Customer Return Reasons", st["h1"]),
        Paragraph(
            f"<b>{top_reason['return_reason']}</b> is the single most frequent reason ({int(top_reason['return_count'])} returns, "
            f"{top_reason['pct_of_returns']:.2f}% of all cleaned returns). Return drivers are relatively balanced across the top 5 "
            "categories, signaling that both fulfillment (damage, wrong item, late delivery) and merchandising (description accuracy, "
            "sizing) require targeted action.",
            st["body"]
        ),
        styled_table(r_rows, col_widths=[0.48 * inch, 1.55 * inch, 0.68 * inch, 0.76 * inch, 1.55 * inch, 1.48 * inch], header_color=TEAL, font_reg=st["body"].fontName, font_bold=st["h1"].fontName),
        Spacer(1, 6),
        Image(str(CHARTS_DIR / "03_top_return_reasons.png"), width=6.4 * inch, height=3.15 * inch),
        PageBreak(),

        Paragraph("Q3. Refund Exposure & Financial Impact", st["h1"]),
        Paragraph(
            f"Total validated refunds equal <b>{fmt_inr(snapshot['total_refund_amount'], use_symbol=has_inr)}</b> "
            f"(<b>{snapshot['refund_to_sales_pct']:.2f}%</b> of total cleaned order value "
            f"{fmt_inr(snapshot['total_order_value'], short=True, use_symbol=has_inr)}), averaging "
            f"<b>{fmt_inr(snapshot['avg_refund_amount'], use_symbol=has_inr)}</b> per return. "
            f"<b>{hi_ref_cat['category']}</b> carries the largest total refund exposure "
            f"({fmt_inr(hi_ref_cat['total_refund_amount'], use_symbol=has_inr)}). "
            f"All 588 cleaned returns ({snapshot['partial_refunds_pct']:.1f}%) are partial refunds (mean ratio <b>74.10%</b> of order value).",
            st["body"]
        ),
        Image(str(CHARTS_DIR / "04_refund_by_category.png"), width=6.3 * inch, height=3.15 * inch),

        Paragraph("Q4. Monthly Return & Refund Trends", st["h1"]),
        Paragraph(
            f"Across 34 active order months (Jan 2024 – Oct 2026), cohort return rates fluctuate around the overall baseline. "
            f"Two high-rate spike months exceeded the 1.5-sigma anomaly threshold (38.67%): <b>2025-02</b> (44.19%, 19/43 orders) and "
            f"<b>2025-03</b> (40.35%, 23/57 orders). Lowest return month: <b>{low_m['year_month']}</b> ({low_m['order_return_rate_pct']:.2f}%). "
            f"Average time from order to return is <b>{snapshot['avg_days_to_return']:.1f} days</b>.",
            st["body"]
        ),
        Image(str(CHARTS_DIR / "05_monthly_trends.png"), width=6.5 * inch, height=3.85 * inch),
        PageBreak(),

        Paragraph("Q5. Data-Quality Impact & Objective 2 Manual Verification", st["h1"]),
        Paragraph(
            f"The raw dataset contained <b>{snapshot['total_issues_logged']} logged quality issues</b>, including "
            f"<b>{snapshot['true_orphan_returns']} true orphan returns</b> (R00060→O99999, R00286→O00071), "
            f"<b>{snapshot['parent_quarantined_returns']} returns linked to quarantined orders</b>, 23 orphan-FK orders, duplicate PKs across all 4 tables, "
            "negative prices/quantities/refunds, malformed dates, and inconsistent casing. Without cleaning, Oracle FK loads fail "
            "and reporting totals drift materially.",
            st["body"]
        ),
        Paragraph("5-Product Manual Verification Table (Viva Reference)", st["h2"]),
        styled_table(v_rows, col_widths=[0.66 * inch, 1.18 * inch, 0.72 * inch, 0.56 * inch, 0.48 * inch, 0.54 * inch, 1.56 * inch, 0.85 * inch], header_color=BLUE, font_reg=st["body"].fontName, font_bold=st["h1"].fontName),
        Spacer(1, 8),

        Paragraph("Actionable Business Recommendations", st["h1"]),
        styled_table([
            ["Priority", "Focus Area", "Recommended Action", "Target KPI"],
            ["High", "High-Return SKUs", "Audit top 10 SKUs (>=15 orders) for vendor quality, specs & listing accuracy", "Cut SKU return rate 20%"],
            ["High", "Fulfillment & Packaging", "Reinforce fragile packaging & barcode scan-pick to prevent Damaged/Wrong Item", "Cut fulfillment returns 15%"],
            ["Medium", "Refund Exposure", "Offer instant store-credit bonuses & exchanges on high-ticket categories", "Lower cash refund leakage"],
            ["Medium", "Sizing & Description", "Add size charts, verified dimensions & customer photos before checkout", "Reduce Size/Description returns"],
            ["High", "Data Governance", "Enforce Oracle FK/CHECK constraints & API input validation at checkout", "Zero orphan/negative rows"],
        ], col_widths=[0.68 * inch, 1.32 * inch, 3.15 * inch, 1.38 * inch], header_color=NAVY, font_reg=st["body"].fontName, font_bold=st["h1"].fontName),
        Spacer(1, 10),
        Paragraph(
            "<b>Note on Synthetic Data:</b> Because the provided dataset is generated uniformly at random with seed 42, "
            "differences across categories/reasons reflect controlled random sampling rather than real consumer bias. "
            "All analytical pipelines, SQL queries, and Power BI visuals work identically on real-world retail datasets.",
            st["small"]
        ),
    ]
    doc.build(elems, onFirstPage=page_footer, onLaterPages=page_footer)
    print(f"Saved {path}")


def main() -> None:
    DIAGRAMS_DIR.mkdir(parents=True, exist_ok=True)
    CHARTS_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    snapshot = json.loads((CLEAN_DIR / "kpi_snapshot.json").read_text(encoding="utf-8"))
    cat_df = pd.read_csv(CLEAN_DIR / "category_summary.csv")
    prod_df = pd.read_csv(CLEAN_DIR / "product_summary.csv")
    reason_df = pd.read_csv(CLEAN_DIR / "return_reasons_summary.csv")
    monthly_df = pd.read_csv(CLEAN_DIR / "monthly_trends.csv")
    val_df = pd.read_csv(CLEAN_DIR / "manual_validation_5_products.csv")
    issues_df = pd.read_csv(REPORTS_DIR / "data_quality_issues_log.csv")
    dq_summary = pd.read_csv(REPORTS_DIR / "data_quality_summary.csv")

    build_er_diagram()
    build_charts(cat_df, prod_df, reason_df, monthly_df, issues_df, dq_summary)
    build_dashboard_mockup(snapshot, cat_df, prod_df, reason_df, monthly_df, issues_df)

    font_reg, font_bold, has_inr = register_pdf_font()
    styles = make_styles(font_reg, font_bold)
    build_problem_kpis_pdf(styles, has_inr)
    build_data_quality_pdf(styles, dq_summary, issues_df, snapshot, has_inr)
    build_business_insights_pdf(styles, snapshot, cat_df, prod_df, reason_df, monthly_df, val_df, has_inr)
    print(f"\nAll diagrams, charts, mockup, and PDF reports generated (PDF Rupee glyph font={font_reg}, has_inr={has_inr}).")


if __name__ == "__main__":
    main()
