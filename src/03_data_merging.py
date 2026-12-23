"""Merge cleaned datasets and compute KPI tables, trends, and 5-product validation.

Reads:
    data/cleaned/{customers,products,orders,returns}_cleaned.csv
    reports/data_quality_issues_log.csv

Writes:
    data/cleaned/master_orders_returns.csv
    data/cleaned/product_summary.csv
    data/cleaned/category_summary.csv
    data/cleaned/monthly_trends.csv
    data/cleaned/return_reasons_summary.csv
    data/cleaned/manual_validation_5_products.csv
    data/cleaned/data_quality_for_powerbi.csv
    data/cleaned/kpi_snapshot.json

Run from the project root:
    python src/03_data_merging.py
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CLEAN_DIR = ROOT / "data" / "cleaned"
REPORTS_DIR = ROOT / "reports"


def main() -> None:
    customers = pd.read_csv(CLEAN_DIR / "customers_cleaned.csv")
    products = pd.read_csv(CLEAN_DIR / "products_cleaned.csv")
    orders = pd.read_csv(CLEAN_DIR / "orders_cleaned.csv")
    returns = pd.read_csv(CLEAN_DIR / "returns_cleaned.csv")
    issues = pd.read_csv(REPORTS_DIR / "data_quality_issues_log.csv")
    dq_summary = pd.read_csv(REPORTS_DIR / "data_quality_summary.csv")

    # Merge master analytical table (order-grain left join to returns, products, customers)
    master = (
        orders.merge(
            products[["product_id", "product_name", "category", "price"]].rename(
                columns={"price": "catalog_price"}
            ),
            on="product_id",
            how="left",
        )
        .merge(
            customers[["customer_id", "customer_name", "gender", "age", "city"]],
            on="customer_id",
            how="left",
        )
        .merge(
            returns[
                [
                    "return_id",
                    "order_id",
                    "return_date",
                    "return_reason",
                    "refund_amount",
                    "return_status",
                    "refund_method",
                    "is_partial_refund",
                    "refund_ratio_pct",
                ]
            ],
            on="order_id",
            how="left",
        )
    )

    master["is_returned"] = np.where(master["return_id"].notna(), 1, 0)
    master["is_delivered"] = np.where(master["order_status"] == "Delivered", 1, 0)
    master["refund_amount_filled"] = master["refund_amount"].fillna(0.0)
    master["order_dt"] = pd.to_datetime(master["order_date"])
    master["order_month"] = master["order_dt"].dt.to_period("M").astype(str)
    master["return_dt"] = pd.to_datetime(master["return_date"], errors="coerce")
    master["return_month"] = master["return_dt"].dt.to_period("M").astype(str)
    master.loc[master["return_dt"].isna(), "return_month"] = ""
    master["days_to_return"] = (master["return_dt"] - master["order_dt"]).dt.days
    master = master.drop(columns=["order_dt", "return_dt"])

    master.to_csv(CLEAN_DIR / "master_orders_returns.csv", index=False)

    # Product-wise summary
    product_summary = (
        master.groupby(["product_id", "product_name", "category"], as_index=False)
        .agg(
            total_orders=("order_id", "nunique"),
            delivered_orders=("is_delivered", "sum"),
            ordered_quantity=("quantity", "sum"),
            returned_orders=("is_returned", "sum"),
            total_order_value=("total_amount", "sum"),
            total_refund_amount=("refund_amount_filled", "sum"),
        )
    )
    product_summary["order_return_rate_pct"] = (
        product_summary["returned_orders"] / product_summary["total_orders"] * 100.0
    ).round(2)
    product_summary["delivered_return_rate_pct"] = np.where(
        product_summary["delivered_orders"] > 0,
        (product_summary["returned_orders"] / product_summary["delivered_orders"] * 100.0),
        0.0,
    ).round(2)
    product_summary["refund_to_sales_pct"] = np.where(
        product_summary["total_order_value"] > 0,
        (product_summary["total_refund_amount"] / product_summary["total_order_value"] * 100.0),
        0.0,
    ).round(2)
    product_summary["avg_refund_per_return"] = np.where(
        product_summary["returned_orders"] > 0,
        product_summary["total_refund_amount"] / product_summary["returned_orders"],
        0.0,
    ).round(2)
    product_summary["total_order_value"] = product_summary["total_order_value"].round(2)
    product_summary["total_refund_amount"] = product_summary["total_refund_amount"].round(2)
    product_summary = product_summary.sort_values(
        ["order_return_rate_pct", "returned_orders", "total_refund_amount"],
        ascending=[False, False, False],
    ).reset_index(drop=True)
    product_summary.to_csv(CLEAN_DIR / "product_summary.csv", index=False)

    # Category-wise summary
    category_summary = (
        master.groupby("category", as_index=False)
        .agg(
            unique_products=("product_id", "nunique"),
            total_orders=("order_id", "nunique"),
            delivered_orders=("is_delivered", "sum"),
            ordered_quantity=("quantity", "sum"),
            returned_orders=("is_returned", "sum"),
            total_order_value=("total_amount", "sum"),
            total_refund_amount=("refund_amount_filled", "sum"),
        )
    )
    category_summary["order_return_rate_pct"] = (
        category_summary["returned_orders"] / category_summary["total_orders"] * 100.0
    ).round(2)
    category_summary["delivered_return_rate_pct"] = (
        category_summary["returned_orders"] / category_summary["delivered_orders"] * 100.0
    ).round(2)
    category_summary["refund_to_sales_pct"] = (
        category_summary["total_refund_amount"] / category_summary["total_order_value"] * 100.0
    ).round(2)
    category_summary["avg_refund_per_return"] = np.where(
        category_summary["returned_orders"] > 0,
        category_summary["total_refund_amount"] / category_summary["returned_orders"],
        0.0,
    ).round(2)
    category_summary["total_order_value"] = category_summary["total_order_value"].round(2)
    category_summary["total_refund_amount"] = category_summary["total_refund_amount"].round(2)
    category_summary = category_summary.sort_values(
        "order_return_rate_pct", ascending=False
    ).reset_index(drop=True)
    category_summary.to_csv(CLEAN_DIR / "category_summary.csv", index=False)

    # Return reasons summary (all + top 5)
    reason_summary = (
        returns.groupby("return_reason", as_index=False)
        .agg(
            return_count=("return_id", "nunique"),
            total_refund_amount=("refund_amount", "sum"),
            avg_refund_amount=("refund_amount", "mean"),
        )
        .sort_values(["return_count", "total_refund_amount"], ascending=[False, False])
        .reset_index(drop=True)
    )
    reason_summary["pct_of_returns"] = (
        reason_summary["return_count"] / len(returns) * 100.0
    ).round(2)
    reason_summary["total_refund_amount"] = reason_summary["total_refund_amount"].round(2)
    reason_summary["avg_refund_amount"] = reason_summary["avg_refund_amount"].round(2)
    reason_summary["rank"] = np.arange(1, len(reason_summary) + 1)
    reason_summary.to_csv(CLEAN_DIR / "return_reasons_summary.csv", index=False)

    # Monthly trends (cohort by order_month, plus returns booked by return_month)
    ord_monthly = (
        master.groupby("order_month", as_index=False)
        .agg(
            total_orders=("order_id", "nunique"),
            delivered_orders=("is_delivered", "sum"),
            cohort_returned_orders=("is_returned", "sum"),
            total_order_value=("total_amount", "sum"),
            cohort_refund_amount=("refund_amount_filled", "sum"),
        )
        .rename(columns={"order_month": "year_month"})
    )
    ret_monthly = (
        master[master["return_month"] != ""]
        .groupby("return_month", as_index=False)
        .agg(
            returns_received=("return_id", "nunique"),
            refunds_issued=("refund_amount", "sum"),
        )
        .rename(columns={"return_month": "year_month"})
    )
    monthly = ord_monthly.merge(ret_monthly, on="year_month", how="outer").sort_values("year_month").fillna(0)
    monthly["total_orders"] = monthly["total_orders"].astype(int)
    monthly["delivered_orders"] = monthly["delivered_orders"].astype(int)
    monthly["cohort_returned_orders"] = monthly["cohort_returned_orders"].astype(int)
    monthly["returns_received"] = monthly["returns_received"].astype(int)
    monthly["order_return_rate_pct"] = np.where(
        monthly["total_orders"] > 0,
        monthly["cohort_returned_orders"] / monthly["total_orders"] * 100.0,
        0.0,
    ).round(2)
    monthly["total_order_value"] = monthly["total_order_value"].round(2)
    monthly["cohort_refund_amount"] = monthly["cohort_refund_amount"].round(2)
    monthly["refunds_issued"] = monthly["refunds_issued"].round(2)
    monthly.to_csv(CLEAN_DIR / "monthly_trends.csv", index=False)

    # Select 5 high-volume / interesting products for manual verification (Objective 2 & viva)
    # Pick top 3 by return rate with >= 18 orders, plus 1 Electronics & 1 lowest-rate product with >= 18 orders
    eligible = product_summary[product_summary["total_orders"] >= 18].copy()
    pick_ids: list[str] = []
    for pid in eligible.head(3)["product_id"]:
        pick_ids.append(pid)
    # Pick one more from highest total_refund_amount not already selected
    for pid in eligible.sort_values("total_refund_amount", ascending=False)["product_id"]:
        if pid not in pick_ids:
            pick_ids.append(pid)
            break
    # Pick lowest return rate product for contrast
    for pid in eligible.sort_values("order_return_rate_pct", ascending=True)["product_id"]:
        if pid not in pick_ids:
            pick_ids.append(pid)
            break
    manual_val = product_summary[product_summary["product_id"].isin(pick_ids)].copy()
    manual_val["manual_check_formula"] = manual_val.apply(
        lambda r: f"({int(r['returned_orders'])} / {int(r['total_orders'])}) * 100 = {r['order_return_rate_pct']:.2f}%",
        axis=1,
    )
    manual_val = manual_val.sort_values("order_return_rate_pct", ascending=False).reset_index(drop=True)
    manual_val.to_csv(CLEAN_DIR / "manual_validation_5_products.csv", index=False)

    # Data quality summary table for Power BI visuals
    dq_powerbi = (
        issues.groupby(["table_name", "issue_type", "severity"], as_index=False)
        .agg(issue_count=("record_id", "count"))
        .sort_values(["issue_count", "table_name"], ascending=[False, True])
        .reset_index(drop=True)
    )
    dq_powerbi.to_csv(CLEAN_DIR / "data_quality_for_powerbi.csv", index=False)

    # Overall KPI snapshot JSON (single source of truth for SQL verification, reports & README)
    total_orders = int(orders["order_id"].nunique())
    delivered_orders = int((orders["order_status"] == "Delivered").sum())
    returned_orders = int(returns["order_id"].nunique())
    total_returns = int(returns["return_id"].nunique())
    total_order_value = round(float(orders["total_amount"].sum()), 2)
    total_refund = round(float(returns["refund_amount"].sum()), 2)
    avg_refund = round(float(returns["refund_amount"].mean()), 2)
    median_refund = round(float(returns["refund_amount"].median()), 2)
    true_orphan_returns = int((issues["issue_type"] == "Orphan Return").sum())
    parent_quarantined_returns = int((issues["issue_type"] == "Orphan Return (Parent Quarantined)").sum())
    partial_refunds = int((returns["is_partial_refund"] == "Yes").sum())
    repeated_order_returns = int((returns["returns_for_order_count"] > 1).sum())
    ret_with_prod = returns.merge(orders[["order_id", "product_id"]], on="order_id", how="left")
    products_with_repeated_returns = int((ret_with_prod["product_id"].value_counts() > 1).sum())
    avg_days_to_return = round(float(master["days_to_return"].dropna().mean()), 2)

    snapshot = {
        "raw_row_counts": {
            row["table_name"]: int(row["raw_rows"]) for _, row in dq_summary.iterrows()
        },
        "cleaned_row_counts": {
            row["table_name"]: int(row["cleaned_rows"]) for _, row in dq_summary.iterrows()
        },
        "quarantined_row_counts": {
            row["table_name"]: int(row["quarantined_rows"]) for _, row in dq_summary.iterrows()
        },
        "total_issues_logged": int(len(issues)),
        "total_orders": total_orders,
        "delivered_orders": delivered_orders,
        "total_returned_orders": returned_orders,
        "total_return_transactions": total_returns,
        "overall_order_return_rate_pct": round(returned_orders / total_orders * 100.0, 2),
        "delivered_return_rate_pct": round(returned_orders / delivered_orders * 100.0, 2),
        "total_order_value": total_order_value,
        "total_refund_amount": total_refund,
        "refund_to_sales_pct": round(total_refund / total_order_value * 100.0, 2),
        "avg_refund_amount": avg_refund,
        "median_refund_amount": median_refund,
        "avg_days_to_return": avg_days_to_return,
        "true_orphan_returns": true_orphan_returns,
        "parent_quarantined_returns": parent_quarantined_returns,
        "partial_refunds_count": partial_refunds,
        "partial_refunds_pct": round(partial_refunds / total_returns * 100.0, 2),
        "repeated_order_returns": repeated_order_returns,
        "products_with_repeated_returns": products_with_repeated_returns,
        "top_return_reason": str(reason_summary.iloc[0]["return_reason"]),
        "top_return_category": str(category_summary.iloc[0]["category"]),
        "highest_refund_category": str(
            category_summary.sort_values("total_refund_amount", ascending=False).iloc[0]["category"]
        ),
        "highest_return_product": str(product_summary.iloc[0]["product_id"]),
        "manual_validation_products": manual_val["product_id"].tolist(),
        "return_status_counts": {k: int(v) for k, v in returns["return_status"].value_counts().to_dict().items()},
        "refund_method_counts": {k: int(v) for k, v in returns["refund_method"].value_counts().to_dict().items()},
        "city_return_summary": (
            master.groupby("city", as_index=False)
            .agg(
                total_orders=("order_id", "nunique"),
                returned_orders=("is_returned", "sum"),
                total_refund=("refund_amount_filled", "sum"),
            )
            .assign(return_rate_pct=lambda d: (d["returned_orders"] / d["total_orders"] * 100).round(2))
            .sort_values("total_refund", ascending=False)
            .to_dict(orient="records")
        ),
    }

    with (CLEAN_DIR / "kpi_snapshot.json").open("w", encoding="utf-8") as f:
        json.dump(snapshot, f, indent=2)

    print("=== OVERALL KPI SNAPSHOT ===")
    for k in [
        "total_orders", "delivered_orders", "total_returned_orders",
        "overall_order_return_rate_pct", "delivered_return_rate_pct",
        "total_order_value", "total_refund_amount", "refund_to_sales_pct",
        "avg_refund_amount", "avg_days_to_return",
        "true_orphan_returns", "parent_quarantined_returns",
        "partial_refunds_count", "partial_refunds_pct",
    ]:
        print(f"  {k}: {snapshot[k]}")

    print("\n=== CATEGORY SUMMARY ===")
    print(category_summary.to_string(index=False))
    print("\n=== RETURN REASONS SUMMARY ===")
    print(reason_summary.to_string(index=False))
    print("\n=== 5-PRODUCT MANUAL VALIDATION ===")
    print(
        manual_val[
            ["product_id", "product_name", "category", "total_orders", "delivered_orders",
             "returned_orders", "order_return_rate_pct", "total_refund_amount", "manual_check_formula"]
        ].to_string(index=False)
    )


if __name__ == "__main__":
    main()
