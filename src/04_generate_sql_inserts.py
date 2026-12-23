"""Generate Oracle SQL data-loading script (sql/02_load_data.sql) from cleaned CSVs.

Produces standard Oracle INSERT statements using TO_DATE('YYYY-MM-DD', 'YYYY-MM-DD')
plus SET DEFINE OFF so it executes cleanly in SQL*Plus, Oracle SQL Developer,
and Oracle Live SQL. Also writes SQL*Loader control files under sql/sqlldr/.

Run from project root:
    python src/04_generate_sql_inserts.py
"""

from __future__ import annotations

import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLEAN_DIR = ROOT / "data" / "cleaned"
REPORTS_DIR = ROOT / "reports"
SQL_DIR = ROOT / "sql"
SQLLDR_DIR = SQL_DIR / "sqlldr"


def sql_str(val: str) -> str:
    if val is None or str(val).strip() == "":
        return "NULL"
    escaped = str(val).replace("'", "''")
    return f"'{escaped}'"


def sql_num(val: str) -> str:
    if val is None or str(val).strip() == "":
        return "NULL"
    return str(val).strip()


def sql_date(val: str) -> str:
    if val is None or str(val).strip() == "":
        return "NULL"
    return f"TO_DATE('{val.strip()}', 'YYYY-MM-DD')"


def load_csv(path: Path) -> list[dict]:
    with path.open("r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def write_sqlldr_ctl_files() -> None:
    SQLLDR_DIR.mkdir(parents=True, exist_ok=True)
    ctls = {
        "customers.ctl": """LOAD DATA
INFILE '../../data/cleaned/customers_cleaned.csv'
BADFILE 'customers.bad'
APPEND INTO TABLE customers
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
    customer_id,
    customer_name,
    gender,
    age,
    city,
    signup_date DATE "YYYY-MM-DD",
    email
)
""",
        "products.ctl": """LOAD DATA
INFILE '../../data/cleaned/products_cleaned.csv'
BADFILE 'products.bad'
APPEND INTO TABLE products
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
    product_id,
    product_name,
    category,
    price,
    stock_quantity
)
""",
        "orders.ctl": """LOAD DATA
INFILE '../../data/cleaned/orders_cleaned.csv'
BADFILE 'orders.bad'
APPEND INTO TABLE orders
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
    order_id,
    customer_id,
    product_id,
    order_date DATE "YYYY-MM-DD",
    quantity,
    unit_price,
    payment_method,
    order_status,
    total_amount
)
""",
        "returns.ctl": """LOAD DATA
INFILE '../../data/cleaned/returns_cleaned.csv'
BADFILE 'returns.bad'
APPEND INTO TABLE returns
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
    return_id,
    order_id,
    return_date DATE "YYYY-MM-DD",
    return_reason,
    refund_amount,
    return_status,
    refund_method,
    is_partial_refund,
    refund_ratio_pct,
    returns_for_order_count
)
""",
    }
    for name, body in ctls.items():
        (SQLLDR_DIR / name).write_text(body, encoding="utf-8")


def main() -> None:
    SQL_DIR.mkdir(parents=True, exist_ok=True)
    customers = load_csv(CLEAN_DIR / "customers_cleaned.csv")
    products = load_csv(CLEAN_DIR / "products_cleaned.csv")
    orders = load_csv(CLEAN_DIR / "orders_cleaned.csv")
    returns = load_csv(CLEAN_DIR / "returns_cleaned.csv")
    quarantined = load_csv(CLEAN_DIR / "quarantined_records.csv")
    audit_log = load_csv(REPORTS_DIR / "data_quality_issues_log.csv")

    lines: list[str] = [
        "-- ============================================================================",
        "-- Project:  Product Returns and Refund Analysis (Retail & E-Commerce)",
        "-- Script:   02_load_data.sql (Auto-generated from cleaned CSV files)",
        "-- Database: Oracle SQL (SQL*Plus / SQL Developer / Live SQL compatible)",
        "-- Note:     Run 01_create_tables.sql first, then execute this script.",
        "-- ============================================================================",
        "SET DEFINE OFF;",
        "SET FEEDBACK OFF;",
        "",
        f"-- 1. CUSTOMERS ({len(customers)} rows)",
    ]

    for r in customers:
        lines.append(
            "INSERT INTO customers (customer_id, customer_name, gender, age, city, signup_date, email) "
            f"VALUES ({sql_str(r['customer_id'])}, {sql_str(r['customer_name'])}, {sql_str(r['gender'])}, "
            f"{sql_num(r['age'])}, {sql_str(r['city'])}, {sql_date(r['signup_date'])}, {sql_str(r['email'])});"
        )

    lines.extend(["COMMIT;", "", f"-- 2. PRODUCTS ({len(products)} rows)"])
    for r in products:
        lines.append(
            "INSERT INTO products (product_id, product_name, category, price, stock_quantity) "
            f"VALUES ({sql_str(r['product_id'])}, {sql_str(r['product_name'])}, {sql_str(r['category'])}, "
            f"{sql_num(r['price'])}, {sql_num(r['stock_quantity'])});"
        )

    lines.extend(["COMMIT;", "", f"-- 3. ORDERS ({len(orders)} rows)"])
    for i, r in enumerate(orders, start=1):
        lines.append(
            "INSERT INTO orders (order_id, customer_id, product_id, order_date, quantity, unit_price, "
            "payment_method, order_status, total_amount) "
            f"VALUES ({sql_str(r['order_id'])}, {sql_str(r['customer_id'])}, {sql_str(r['product_id'])}, "
            f"{sql_date(r['order_date'])}, {sql_num(r['quantity'])}, {sql_num(r['unit_price'])}, "
            f"{sql_str(r['payment_method'])}, {sql_str(r['order_status'])}, {sql_num(r['total_amount'])});"
        )
        if i % 500 == 0:
            lines.append("COMMIT;")

    lines.extend(["COMMIT;", "", f"-- 4. RETURNS ({len(returns)} rows)"])
    for r in returns:
        lines.append(
            "INSERT INTO returns (return_id, order_id, return_date, return_reason, refund_amount, "
            "return_status, refund_method, is_partial_refund, refund_ratio_pct, returns_for_order_count) "
            f"VALUES ({sql_str(r['return_id'])}, {sql_str(r['order_id'])}, {sql_date(r['return_date'])}, "
            f"{sql_str(r['return_reason'])}, {sql_num(r['refund_amount'])}, {sql_str(r['return_status'])}, "
            f"{sql_str(r['refund_method'])}, {sql_str(r['is_partial_refund'])}, "
            f"{sql_num(r['refund_ratio_pct'])}, {sql_num(r['returns_for_order_count'])});"
        )

    lines.extend(["COMMIT;", "", f"-- 5. DATA QUALITY QUARANTINE ({len(quarantined)} rows)"])
    for r in quarantined:
        payload = r["raw_payload_json"][:1990]
        lines.append(
            "INSERT INTO data_quality_quarantine (table_name, raw_row_number, record_id, quarantine_reason, raw_payload_json) "
            f"VALUES ({sql_str(r['table_name'])}, {sql_num(r['raw_row_number'])}, {sql_str(r['record_id'])}, "
            f"{sql_str(r['quarantine_reason'][:490])}, {sql_str(payload)});"
        )

    lines.extend(["COMMIT;", "", f"-- 6. DATA QUALITY AUDIT LOG ({len(audit_log)} rows)"])
    for r in audit_log:
        lines.append(
            "INSERT INTO data_quality_audit_log (table_name, raw_row_number, record_id, column_name, "
            "issue_type, raw_value, action_taken, cleaned_value, severity) "
            f"VALUES ({sql_str(r['table_name'])}, {sql_num(r['raw_row_number'])}, {sql_str(r['record_id'])}, "
            f"{sql_str(r['column_name'])}, {sql_str(r['issue_type'])}, {sql_str(r['raw_value'][:490])}, "
            f"{sql_str(r['action_taken'][:290])}, {sql_str(r['cleaned_value'][:490])}, {sql_str(r['severity'])});"
        )

    lines.extend(
        [
            "COMMIT;",
            "SET FEEDBACK ON;",
            "",
            "-- Verification row counts",
            "SELECT 'customers' AS table_name, COUNT(*) AS row_count FROM customers",
            "UNION ALL SELECT 'products', COUNT(*) FROM products",
            "UNION ALL SELECT 'orders', COUNT(*) FROM orders",
            "UNION ALL SELECT 'returns', COUNT(*) FROM returns",
            "UNION ALL SELECT 'data_quality_quarantine', COUNT(*) FROM data_quality_quarantine",
            "UNION ALL SELECT 'data_quality_audit_log', COUNT(*) FROM data_quality_audit_log;",
            "",
        ]
    )

    out_path = SQL_DIR / "02_load_data.sql"
    out_path.write_text("\n".join(lines), encoding="utf-8")
    write_sqlldr_ctl_files()
    print(f"Wrote {out_path} ({len(lines):,} lines) and SQL*Loader .ctl files in {SQLLDR_DIR}")


if __name__ == "__main__":
    main()
