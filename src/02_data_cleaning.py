"""Clean and audit raw e-commerce returns & refunds datasets using Pandas.

Reads:
    data/raw/{customers,products,orders,returns}.csv

Writes:
    data/cleaned/{customers,products,orders,returns}_cleaned.csv
    data/cleaned/quarantined_records.csv
    reports/data_quality_issues_log.csv
    reports/data_quality_summary.csv
    reports/data_quality_report.csv

Run from the project root:
    python src/02_data_cleaning.py
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
CLEAN_DIR = ROOT / "data" / "cleaned"
REPORTS_DIR = ROOT / "reports"

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")

CANONICAL_REASONS = {
    "damaged": "Damaged",
    "wrong item": "Wrong Item",
    "not as described": "Not As Described",
    "late delivery": "Late Delivery",
    "changed mind": "Changed Mind",
    "size issue": "Size Issue",
}

CANONICAL_METHODS = {
    "original payment": "Original Payment",
    "store credit": "Store Credit",
    "upi": "UPI",
}

CANONICAL_STATUS = {
    "refunded": "Refunded",
    "approved": "Approved",
    "pending": "Pending",
    "rejected": "Rejected",
}

CANONICAL_ORDER_STATUS = {
    "delivered": "Delivered",
    "shipped": "Shipped",
    "cancelled": "Cancelled",
}


class IssueLogger:
    """Collects every detected data-quality anomaly for full auditability."""

    def __init__(self) -> None:
        self.issues: list[dict] = []
        self.quarantined: list[dict] = []

    def log(
        self,
        table: str,
        row_index: int,
        record_id: str,
        column: str,
        issue_type: str,
        raw_value: object,
        action_taken: str,
        cleaned_value: object,
        severity: str = "Medium",
    ) -> None:
        self.issues.append(
            {
                "table_name": table,
                "raw_row_number": int(row_index) + 2,  # 1-indexed incl. CSV header
                "record_id": str(record_id),
                "column_name": column,
                "issue_type": issue_type,
                "raw_value": "" if pd.isna(raw_value) else str(raw_value),
                "action_taken": action_taken,
                "cleaned_value": "" if pd.isna(cleaned_value) else str(cleaned_value),
                "severity": severity,
            }
        )

    def quarantine(
        self,
        table: str,
        row_index: int,
        record_id: str,
        reason: str,
        row_dict: dict,
    ) -> None:
        self.quarantined.append(
            {
                "table_name": table,
                "raw_row_number": int(row_index) + 2,
                "record_id": str(record_id),
                "quarantine_reason": reason,
                "raw_payload_json": json.dumps(
                    {k: ("" if pd.isna(v) else str(v)) for k, v in row_dict.items()},
                    ensure_ascii=False,
                ),
            }
        )


def read_raw(filename: str) -> pd.DataFrame:
    return pd.read_csv(RAW_DIR / filename, dtype=str, keep_default_na=False)


def clean_customers(df: pd.DataFrame, logger: IssueLogger) -> pd.DataFrame:
    out = df.copy()
    keep_mask = pd.Series(True, index=out.index)

    # 1. Duplicate primary keys (keep first occurrence)
    dup_mask = out.duplicated(subset=["customer_id"], keep="first")
    for idx in out.index[dup_mask]:
        rec = out.loc[idx]
        logger.log(
            "customers", idx, rec["customer_id"], "customer_id",
            "Duplicate Primary Key", rec["customer_id"],
            "Quarantined (kept first occurrence)", "REMOVED", "High"
        )
        logger.quarantine("customers", idx, rec["customer_id"], "Duplicate customer_id", rec.to_dict())
        keep_mask.loc[idx] = False

    # 2. City missing values & casing inconsistencies
    for idx in out.index[keep_mask]:
        raw_city = out.at[idx, "city"].strip()
        cid = out.at[idx, "customer_id"]
        if raw_city == "":
            logger.log(
                "customers", idx, cid, "city",
                "Missing Value", "", "Imputed with 'Unknown'", "Unknown", "Medium"
            )
            out.at[idx, "city"] = "Unknown"
        else:
            canon = raw_city.title()
            if canon != raw_city:
                logger.log(
                    "customers", idx, cid, "city",
                    "Inconsistent Text Casing", raw_city,
                    "Standardized to Title Case", canon, "Low"
                )
            out.at[idx, "city"] = canon

    # 3. Age numeric check (valid range: 18-100)
    age_num = pd.to_numeric(out["age"], errors="coerce")
    valid_ages = age_num[keep_mask & age_num.between(18, 100)]
    median_age = int(round(valid_ages.median()))
    for idx in out.index[keep_mask]:
        raw_age = out.at[idx, "age"]
        val = age_num.at[idx]
        cid = out.at[idx, "customer_id"]
        if pd.isna(val) or not (18 <= val <= 100):
            logger.log(
                "customers", idx, cid, "age",
                "Invalid Value", raw_age,
                f"Imputed with median valid age ({median_age})", median_age, "Medium"
            )
            age_num.at[idx] = median_age
    out["age"] = age_num.astype(int)

    # 4. Email format validation
    for idx in out.index[keep_mask]:
        raw_email = out.at[idx, "email"].strip()
        cid = out.at[idx, "customer_id"]
        if raw_email == "" or not EMAIL_RE.match(raw_email):
            issue = "Missing Value" if raw_email == "" else "Invalid Format"
            logger.log(
                "customers", idx, cid, "email",
                issue, raw_email,
                "Cleared invalid email to NULL", "", "Low"
            )
            out.at[idx, "email"] = ""

    # 5. Trim & validate signup_date
    out["customer_name"] = out["customer_name"].str.strip()
    out["gender"] = out["gender"].str.strip().str.title()
    parsed_signup = pd.to_datetime(out["signup_date"], format="%Y-%m-%d", errors="coerce")
    for idx in out.index[keep_mask & parsed_signup.isna()]:
        logger.log(
            "customers", idx, out.at[idx, "customer_id"], "signup_date",
            "Malformed Date", out.at[idx, "signup_date"],
            "Quarantined", "REMOVED", "High"
        )
        logger.quarantine("customers", idx, out.at[idx, "customer_id"], "Malformed signup_date", out.loc[idx].to_dict())
        keep_mask.loc[idx] = False
    out["signup_date"] = parsed_signup.dt.strftime("%Y-%m-%d")

    return out.loc[keep_mask].reset_index(drop=True)


def clean_products(df: pd.DataFrame, orders_raw: pd.DataFrame, logger: IssueLogger) -> pd.DataFrame:
    out = df.copy()
    keep_mask = pd.Series(True, index=out.index)

    # Build lookup of valid unit_price from raw orders for exact recovery
    ord_prices = orders_raw[["product_id", "unit_price"]].copy()
    ord_prices["unit_price_num"] = pd.to_numeric(ord_prices["unit_price"], errors="coerce")
    ord_prices = ord_prices[ord_prices["unit_price_num"] > 0]
    recovered_price_map = ord_prices.groupby("product_id")["unit_price_num"].median().to_dict()

    # 1. Duplicate primary keys
    dup_mask = out.duplicated(subset=["product_id"], keep="first")
    for idx in out.index[dup_mask]:
        rec = out.loc[idx]
        logger.log(
            "products", idx, rec["product_id"], "product_id",
            "Duplicate Primary Key", rec["product_id"],
            "Quarantined (kept first occurrence)", "REMOVED", "High"
        )
        logger.quarantine("products", idx, rec["product_id"], "Duplicate product_id", rec.to_dict())
        keep_mask.loc[idx] = False

    # 2. Category text casing standardization
    for idx in out.index[keep_mask]:
        raw_cat = out.at[idx, "category"].strip()
        pid = out.at[idx, "product_id"]
        if raw_cat == "":
            logger.log(
                "products", idx, pid, "category",
                "Missing Value", "", "Imputed with 'Unknown'", "Unknown", "Medium"
            )
            out.at[idx, "category"] = "Unknown"
        else:
            canon = raw_cat.title()
            if canon != raw_cat:
                logger.log(
                    "products", idx, pid, "category",
                    "Inconsistent Text Casing", raw_cat,
                    "Standardized to Title Case", canon, "Low"
                )
            out.at[idx, "category"] = canon

    # 3. Price validation & recovery from orders (fallback: category median)
    price_num = pd.to_numeric(out["price"], errors="coerce")
    valid_prices_df = out.loc[keep_mask & (price_num > 0), ["category"]].copy()
    valid_prices_df["price"] = price_num.loc[valid_prices_df.index]
    cat_median_price = valid_prices_df.groupby("category")["price"].median().to_dict()
    global_median_price = float(valid_prices_df["price"].median())

    for idx in out.index[keep_mask]:
        raw_price = out.at[idx, "price"]
        val = price_num.at[idx]
        pid = out.at[idx, "product_id"]
        if pd.isna(val) or val <= 0:
            issue_type = "Missing Value" if str(raw_price).strip() == "" else "Invalid Value"
            if pid in recovered_price_map:
                new_price = round(float(recovered_price_map[pid]), 2)
                action = f"Recovered exact unit_price from orders ({new_price:.2f})"
            else:
                new_price = round(float(cat_median_price.get(out.at[idx, "category"], global_median_price)), 2)
                action = f"Imputed with category median price ({new_price:.2f})"
            logger.log(
                "products", idx, pid, "price",
                issue_type, raw_price, action, f"{new_price:.2f}", "High"
            )
            price_num.at[idx] = new_price
    out["price"] = price_num.round(2)

    # 4. Stock quantity validation
    stock_num = pd.to_numeric(out["stock_quantity"], errors="coerce")
    for idx in out.index[keep_mask]:
        raw_stock = out.at[idx, "stock_quantity"]
        val = stock_num.at[idx]
        pid = out.at[idx, "product_id"]
        if pd.isna(val) or val < 0:
            issue_type = "Missing Value" if str(raw_stock).strip() == "" else "Invalid Value"
            logger.log(
                "products", idx, pid, "stock_quantity",
                issue_type, raw_stock, "Clamped negative/missing stock to 0", 0, "Medium"
            )
            stock_num.at[idx] = 0
    out["stock_quantity"] = stock_num.astype(int)
    out["product_name"] = out["product_name"].str.strip()

    return out.loc[keep_mask].reset_index(drop=True)


def clean_orders(
    df: pd.DataFrame,
    valid_customer_ids: set[str],
    valid_product_ids: set[str],
    logger: IssueLogger,
) -> pd.DataFrame:
    out = df.copy()
    keep_mask = pd.Series(True, index=out.index)

    # 1. Duplicate primary keys
    dup_mask = out.duplicated(subset=["order_id"], keep="first")
    for idx in out.index[dup_mask]:
        rec = out.loc[idx]
        logger.log(
            "orders", idx, rec["order_id"], "order_id",
            "Duplicate Primary Key", rec["order_id"],
            "Quarantined (kept first occurrence)", "REMOVED", "High"
        )
        logger.quarantine("orders", idx, rec["order_id"], "Duplicate order_id", rec.to_dict())
        keep_mask.loc[idx] = False

    # 2. Row-by-row integrity checks
    qty_num = pd.to_numeric(out["quantity"], errors="coerce")
    unit_num = pd.to_numeric(out["unit_price"], errors="coerce")
    total_num = pd.to_numeric(out["total_amount"], errors="coerce")
    parsed_date = pd.to_datetime(out["order_date"], format="%Y-%m-%d", errors="coerce")

    for idx in out.index[keep_mask]:
        rec = out.loc[idx]
        oid = rec["order_id"]
        reasons: list[str] = []

        # Missing or orphan customer_id
        cid = rec["customer_id"].strip()
        if cid == "":
            logger.log(
                "orders", idx, oid, "customer_id",
                "Missing Foreign Key", "", "Quarantined", "REMOVED", "High"
            )
            reasons.append("Missing customer_id")
        elif cid not in valid_customer_ids:
            logger.log(
                "orders", idx, oid, "customer_id",
                "Orphan Foreign Key", cid, "Quarantined", "REMOVED", "High"
            )
            reasons.append(f"Orphan customer_id ({cid})")

        # Missing or orphan product_id
        pid = rec["product_id"].strip()
        if pid == "":
            logger.log(
                "orders", idx, oid, "product_id",
                "Missing Foreign Key", "", "Quarantined", "REMOVED", "High"
            )
            reasons.append("Missing product_id")
        elif pid not in valid_product_ids:
            logger.log(
                "orders", idx, oid, "product_id",
                "Orphan Foreign Key", pid, "Quarantined", "REMOVED", "High"
            )
            reasons.append(f"Orphan product_id ({pid})")

        # Malformed order_date
        if pd.isna(parsed_date.at[idx]):
            logger.log(
                "orders", idx, oid, "order_date",
                "Malformed Date", rec["order_date"], "Quarantined", "REMOVED", "High"
            )
            reasons.append(f"Malformed order_date ({rec['order_date']})")

        # Invalid quantity
        if pd.isna(qty_num.at[idx]) or qty_num.at[idx] <= 0:
            logger.log(
                "orders", idx, oid, "quantity",
                "Invalid Value", rec["quantity"], "Quarantined", "REMOVED", "High"
            )
            reasons.append(f"Invalid quantity ({rec['quantity']})")

        # Invalid unit_price
        if pd.isna(unit_num.at[idx]) or unit_num.at[idx] <= 0:
            logger.log(
                "orders", idx, oid, "unit_price",
                "Invalid Value", rec["unit_price"], "Quarantined", "REMOVED", "High"
            )
            reasons.append(f"Invalid unit_price ({rec['unit_price']})")

        # Invalid total_amount
        if pd.isna(total_num.at[idx]) or total_num.at[idx] <= 0:
            logger.log(
                "orders", idx, oid, "total_amount",
                "Invalid Value", rec["total_amount"], "Quarantined", "REMOVED", "High"
            )
            reasons.append(f"Invalid total_amount ({rec['total_amount']})")

        # Text standardization on order_status
        raw_status = rec["order_status"].strip()
        canon_status = CANONICAL_ORDER_STATUS.get(raw_status.lower(), "Unknown")
        if raw_status != canon_status:
            logger.log(
                "orders", idx, oid, "order_status",
                "Inconsistent Text Casing" if canon_status != "Unknown" else "Invalid Value",
                raw_status, f"Standardized to '{canon_status}'", canon_status, "Low"
            )
        out.at[idx, "order_status"] = canon_status

        if reasons:
            logger.quarantine("orders", idx, oid, "; ".join(reasons), rec.to_dict())
            keep_mask.loc[idx] = False
        else:
            # Verify total_amount consistency
            expected_total = round(float(qty_num.at[idx]) * float(unit_num.at[idx]), 2)
            if abs(float(total_num.at[idx]) - expected_total) > 0.01:
                logger.log(
                    "orders", idx, oid, "total_amount",
                    "Calculation Mismatch", rec["total_amount"],
                    "Recalculated quantity * unit_price", f"{expected_total:.2f}", "Medium"
                )
                total_num.at[idx] = expected_total

    out["order_date"] = parsed_date.dt.strftime("%Y-%m-%d")
    out["quantity"] = qty_num.fillna(0).astype(int)
    out["unit_price"] = unit_num.round(2)
    out["total_amount"] = total_num.round(2)
    out["payment_method"] = out["payment_method"].str.strip()
    return out.loc[keep_mask].reset_index(drop=True)


def clean_returns(
    df: pd.DataFrame,
    raw_order_ids: set[str],
    cleaned_orders: pd.DataFrame,
    logger: IssueLogger,
) -> pd.DataFrame:
    out = df.copy()
    keep_mask = pd.Series(True, index=out.index)

    order_date_map = dict(zip(cleaned_orders["order_id"], cleaned_orders["order_date"]))
    order_total_map = dict(zip(cleaned_orders["order_id"], cleaned_orders["total_amount"]))

    # 1. Duplicate primary keys
    dup_mask = out.duplicated(subset=["return_id"], keep="first")
    for idx in out.index[dup_mask]:
        rec = out.loc[idx]
        logger.log(
            "returns", idx, rec["return_id"], "return_id",
            "Duplicate Primary Key", rec["return_id"],
            "Quarantined (kept first occurrence)", "REMOVED", "High"
        )
        logger.quarantine("returns", idx, rec["return_id"], "Duplicate return_id", rec.to_dict())
        keep_mask.loc[idx] = False

    # 2. Row-by-row checks
    refund_num = pd.to_numeric(out["refund_amount"], errors="coerce")
    parsed_ret_date = pd.to_datetime(out["return_date"], format="%Y-%m-%d", errors="coerce")

    for idx in out.index[keep_mask]:
        rec = out.loc[idx]
        rid = rec["return_id"]
        oid = rec["order_id"].strip()
        reasons: list[str] = []

        # Orphan order_id check (distinguish true orphan vs parent quarantined)
        if oid == "":
            logger.log(
                "returns", idx, rid, "order_id",
                "Missing Foreign Key", "", "Quarantined", "REMOVED", "High"
            )
            reasons.append("Missing order_id")
        elif oid not in raw_order_ids:
            logger.log(
                "returns", idx, rid, "order_id",
                "Orphan Return", oid, "Quarantined (no matching order in raw data)", "REMOVED", "Critical"
            )
            reasons.append(f"True orphan return (order_id {oid} does not exist)")
        elif oid not in order_date_map:
            logger.log(
                "returns", idx, rid, "order_id",
                "Orphan Return (Parent Quarantined)", oid,
                "Quarantined (parent order failed validation)", "REMOVED", "High"
            )
            reasons.append(f"Parent order quarantined ({oid})")

        # Malformed or chronologically invalid return_date
        if pd.isna(parsed_ret_date.at[idx]):
            logger.log(
                "returns", idx, rid, "return_date",
                "Malformed Date", rec["return_date"], "Quarantined", "REMOVED", "High"
            )
            reasons.append(f"Malformed return_date ({rec['return_date']})")
        elif oid in order_date_map:
            ord_dt = pd.Timestamp(order_date_map[oid])
            if parsed_ret_date.at[idx] < ord_dt:
                logger.log(
                    "returns", idx, rid, "return_date",
                    "Date Anomaly (Return Before Order)",
                    f"{rec['return_date']} < {order_date_map[oid]}",
                    "Quarantined", "REMOVED", "High"
                )
                reasons.append(f"return_date ({rec['return_date']}) before order_date ({order_date_map[oid]})")

        # Negative/missing refund_amount
        if pd.isna(refund_num.at[idx]) or refund_num.at[idx] < 0:
            issue_type = "Missing Value" if str(rec["refund_amount"]).strip() == "" else "Invalid Value"
            logger.log(
                "returns", idx, rid, "refund_amount",
                issue_type, rec["refund_amount"], "Quarantined", "REMOVED", "High"
            )
            reasons.append(f"Invalid refund_amount ({rec['refund_amount']})")

        # Missing / inconsistent return_reason
        raw_reason = rec["return_reason"].strip()
        if raw_reason == "":
            logger.log(
                "returns", idx, rid, "return_reason",
                "Missing Value", "", "Imputed with 'Unknown'", "Unknown", "Medium"
            )
            out.at[idx, "return_reason"] = "Unknown"
        else:
            canon_reason = CANONICAL_REASONS.get(raw_reason.lower(), raw_reason.title())
            # Note: only log as casing issue if lowercased matches a known reason with wrong casing
            if raw_reason.lower() in CANONICAL_REASONS and raw_reason != canon_reason:
                # Avoid spamming normal Title vs sentence case ("Wrong item" -> "Wrong Item")
                # Check if strictly uppercase or lowercase anomaly
                if raw_reason.islower() or raw_reason.isupper():
                    logger.log(
                        "returns", idx, rid, "return_reason",
                        "Inconsistent Text Casing", raw_reason,
                        f"Standardized to '{canon_reason}'", canon_reason, "Low"
                    )
            out.at[idx, "return_reason"] = canon_reason

        # Return status standardization
        raw_status = rec["return_status"].strip()
        canon_status = CANONICAL_STATUS.get(raw_status.lower(), "Unknown")
        if raw_status.lower() not in CANONICAL_STATUS:
            logger.log(
                "returns", idx, rid, "return_status",
                "Invalid Value", raw_status,
                "Standardized invalid status to 'Unknown' (preserved transaction)", "Unknown", "Medium"
            )
        elif raw_status != canon_status:
            logger.log(
                "returns", idx, rid, "return_status",
                "Inconsistent Text Casing", raw_status,
                f"Standardized to '{canon_status}'", canon_status, "Low"
            )
        out.at[idx, "return_status"] = canon_status

        # Refund method standardization
        raw_method = rec["refund_method"].strip()
        canon_method = CANONICAL_METHODS.get(raw_method.lower(), "Unknown")
        if raw_method != canon_method:
            logger.log(
                "returns", idx, rid, "refund_method",
                "Inconsistent Text Casing" if canon_method != "Unknown" else "Invalid Value",
                raw_method, f"Standardized to '{canon_method}'", canon_method, "Low"
            )
        out.at[idx, "refund_method"] = canon_method

        # Flag refund exceeding order total (if valid)
        if not reasons and oid in order_total_map and refund_num.at[idx] > float(order_total_map[oid]) + 0.01:
            logger.log(
                "returns", idx, rid, "refund_amount",
                "Refund Exceeds Order Total",
                f"{refund_num.at[idx]:.2f} > {order_total_map[oid]:.2f}",
                "Flagged for review", f"{refund_num.at[idx]:.2f}", "High"
            )

        if reasons:
            logger.quarantine("returns", idx, rid, "; ".join(reasons), rec.to_dict())
            keep_mask.loc[idx] = False

    out["return_date"] = parsed_ret_date.dt.strftime("%Y-%m-%d")
    out["refund_amount"] = refund_num.round(2)

    cleaned = out.loc[keep_mask].reset_index(drop=True)

    # 3. Annotate partial refunds & repeated returns per order (non-destructive)
    cleaned["order_total_ref"] = cleaned["order_id"].map(order_total_map).astype(float)
    cleaned["is_partial_refund"] = np.where(
        cleaned["refund_amount"] < (cleaned["order_total_ref"] - 0.01), "Yes", "No"
    )
    cleaned["refund_ratio_pct"] = (
        cleaned["refund_amount"] / cleaned["order_total_ref"] * 100.0
    ).round(2)
    dup_order_counts = cleaned["order_id"].value_counts()
    cleaned["returns_for_order_count"] = cleaned["order_id"].map(dup_order_counts).astype(int)
    cleaned = cleaned.drop(columns=["order_total_ref"])

    return cleaned


def build_summary(
    raw_dfs: dict[str, pd.DataFrame],
    clean_dfs: dict[str, pd.DataFrame],
    issues_df: pd.DataFrame,
    quarantine_df: pd.DataFrame,
) -> pd.DataFrame:
    rows = []
    for table in ["customers", "products", "orders", "returns"]:
        r = raw_dfs[table]
        c = clean_dfs[table]
        t_issues = issues_df[issues_df["table_name"] == table]
        t_quar = quarantine_df[quarantine_df["table_name"] == table]

        pk_col = {
            "customers": "customer_id",
            "products": "product_id",
            "orders": "order_id",
            "returns": "return_id",
        }[table]

        raw_missing = int((r.apply(lambda col: col.str.strip() == "")).sum().sum())
        clean_missing = int(
            c.apply(lambda col: col.isna() | (col.astype(str).str.strip() == "")).sum().sum()
        )
        raw_dups = int(r.duplicated(subset=[pk_col], keep="first").sum())
        clean_dups = int(c.duplicated(subset=[pk_col], keep="first").sum())

        rows.append(
            {
                "table_name": table,
                "raw_rows": len(r),
                "cleaned_rows": len(c),
                "quarantined_rows": len(t_quar),
                "retention_rate_pct": round(len(c) / len(r) * 100.0, 2),
                "raw_missing_cells": raw_missing,
                "cleaned_blank_or_null_cells": clean_missing,
                "raw_duplicate_pks": raw_dups,
                "cleaned_duplicate_pks": clean_dups,
                "total_issues_logged": len(t_issues),
                "critical_or_high_issues": int(t_issues["severity"].isin(["Critical", "High"]).sum()),
            }
        )
    return pd.DataFrame(rows)


def main() -> None:
    CLEAN_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    logger = IssueLogger()

    raw_customers = read_raw("customers.csv")
    raw_products = read_raw("products.csv")
    raw_orders = read_raw("orders.csv")
    raw_returns = read_raw("returns.csv")

    customers_clean = clean_customers(raw_customers, logger)
    products_clean = clean_products(raw_products, raw_orders, logger)
    orders_clean = clean_orders(
        raw_orders,
        valid_customer_ids=set(customers_clean["customer_id"]),
        valid_product_ids=set(products_clean["product_id"]),
        logger=logger,
    )
    returns_clean = clean_returns(
        raw_returns,
        raw_order_ids=set(raw_orders["order_id"]),
        cleaned_orders=orders_clean,
        logger=logger,
    )

    # Post-cleaning assertions
    assert customers_clean["customer_id"].is_unique
    assert products_clean["product_id"].is_unique
    assert orders_clean["order_id"].is_unique
    assert returns_clean["return_id"].is_unique
    assert set(orders_clean["customer_id"]).issubset(set(customers_clean["customer_id"]))
    assert set(orders_clean["product_id"]).issubset(set(products_clean["product_id"]))
    assert set(returns_clean["order_id"]).issubset(set(orders_clean["order_id"]))

    customers_clean.to_csv(CLEAN_DIR / "customers_cleaned.csv", index=False)
    products_clean.to_csv(CLEAN_DIR / "products_cleaned.csv", index=False)
    orders_clean.to_csv(CLEAN_DIR / "orders_cleaned.csv", index=False)
    returns_clean.to_csv(CLEAN_DIR / "returns_cleaned.csv", index=False)

    issues_df = pd.DataFrame(logger.issues)
    quarantine_df = pd.DataFrame(logger.quarantined)
    summary_df = build_summary(
        {
            "customers": raw_customers,
            "products": raw_products,
            "orders": raw_orders,
            "returns": raw_returns,
        },
        {
            "customers": customers_clean,
            "products": products_clean,
            "orders": orders_clean,
            "returns": returns_clean,
        },
        issues_df,
        quarantine_df,
    )

    quarantine_df.to_csv(CLEAN_DIR / "quarantined_records.csv", index=False)
    issues_df.to_csv(REPORTS_DIR / "data_quality_issues_log.csv", index=False)
    summary_df.to_csv(REPORTS_DIR / "data_quality_summary.csv", index=False)
    issues_df.to_csv(REPORTS_DIR / "data_quality_report.csv", index=False)

    print("=== DATA CLEANING SUMMARY ===")
    print(summary_df.to_string(index=False))
    print(f"\nTotal issues logged: {len(issues_df)}")
    print(f"Total rows quarantined: {len(quarantine_df)}")
    print("\nIssues by type:")
    print(issues_df["issue_type"].value_counts().to_string())
    print("\nPartial refunds in cleaned returns:")
    print(returns_clean["is_partial_refund"].value_counts().to_string())
    print(f"\nRepeated return orders (>1 return): {int((returns_clean['returns_for_order_count'] > 1).sum())}")
    print("Repeated returns by product (top 5):")
    ret_with_prod = returns_clean.merge(orders_clean[["order_id", "product_id"]], on="order_id", how="left")
    print(ret_with_prod["product_id"].value_counts().head(5).to_string())
    print("\nAll referential integrity & PK uniqueness assertions PASSED.")


if __name__ == "__main__":
    main()
