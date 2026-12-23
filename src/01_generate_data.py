"""Generate a reproducible synthetic e-commerce returns/refunds dataset.

Run from the project root:
    python src/01_generate_data.py

Only Python's standard library is required. The output is written to data/raw/.
"""

from __future__ import annotations

import csv
import random
from datetime import date, timedelta
from pathlib import Path

SEED = 42
ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
RNG = random.Random(SEED)

N_CUSTOMERS = 500
N_PRODUCTS = 100
N_ORDERS = 2_000
N_RETURNS = 600


def random_date(start: date, end: date) -> date:
    return start + timedelta(days=RNG.randint(0, (end - start).days))


def write_csv(filename: str, rows: list[dict]) -> None:
    path = RAW_DIR / filename
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    print(f"{filename}: {len(rows):,} rows, {len(rows[0]):,} columns")


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    cities = ["Delhi", "Mumbai", "Bengaluru", "Hyderabad", "Pune", "Chennai", "Kolkata", "Jaipur"]
    genders = ["Female", "Male", "Other"]
    categories = ["Electronics", "Fashion", "Home", "Beauty", "Books", "Sports"]
    payment_methods = ["UPI", "Credit Card", "Debit Card", "COD", "Net Banking"]
    order_statuses = ["Delivered", "Shipped", "Cancelled"]
    return_reasons = ["Damaged", "Wrong item", "Not as described", "Late delivery", "Changed mind", "Size issue"]

    customers = []
    for i in range(1, N_CUSTOMERS + 1):
        name = f"Customer {i:04d}"
        customers.append({
            "customer_id": f"C{i:04d}",
            "customer_name": name,
            "gender": RNG.choice(genders),
            "age": RNG.randint(18, 70),
            "city": RNG.choice(cities),
            "signup_date": random_date(date(2022, 1, 1), date(2025, 12, 31)).isoformat(),
            "email": f"customer{i:04d}@example.com",
        })

    products = []
    for i in range(1, N_PRODUCTS + 1):
        category = RNG.choice(categories)
        products.append({
            "product_id": f"P{i:04d}",
            "product_name": f"{category} Product {i:03d}",
            "category": category,
            "price": round(RNG.uniform(199, 49999), 2),
            "stock_quantity": RNG.randint(0, 500),
        })

    customer_ids = [r["customer_id"] for r in customers]
    product_by_id = {r["product_id"]: r for r in products}
    product_ids = list(product_by_id)
    orders = []
    for i in range(1, N_ORDERS + 1):
        product_id = RNG.choice(product_ids)
        qty = RNG.randint(1, 4)
        unit_price = product_by_id[product_id]["price"]
        order_date = random_date(date(2024, 1, 1), date(2026, 10, 31))
        status = RNG.choices(order_statuses, weights=[0.82, 0.12, 0.06])[0]
        orders.append({
            "order_id": f"O{i:05d}",
            "customer_id": RNG.choice(customer_ids),
            "product_id": product_id,
            "order_date": order_date.isoformat(),
            "quantity": qty,
            "unit_price": unit_price,
            "payment_method": RNG.choice(payment_methods),
            "order_status": status,
            "total_amount": round(qty * unit_price, 2),
        })

    # Returns are sampled from delivered orders so the clean baseline is coherent.
    delivered_orders = [o for o in orders if o["order_status"] == "Delivered"]
    selected_orders = RNG.sample(delivered_orders, N_RETURNS)
    returns = []
    for i, order in enumerate(selected_orders, start=1):
        order_dt = date.fromisoformat(order["order_date"])
        ret_dt = min(order_dt + timedelta(days=RNG.randint(2, 30)), date(2026, 11, 30))
        max_refund = float(order["total_amount"])
        refund = round(RNG.uniform(max_refund * 0.5, max_refund), 2)
        returns.append({
            "return_id": f"R{i:05d}",
            "order_id": order["order_id"],
            "return_date": ret_dt.isoformat(),
            "return_reason": RNG.choice(return_reasons),
            "refund_amount": refund,
            "return_status": RNG.choice(["Refunded", "Approved", "Pending", "Rejected"]),
            "refund_method": RNG.choice(["Original Payment", "Store Credit", "UPI"]),
        })

    # Inject realistic data-quality issues in-place, preserving the promised row counts.
    # Customers: missing values, invalid age, inconsistent city casing, duplicate key.
    for idx in [17, 83, 211, 377]:
        customers[idx]["city"] = ""
    customers[24]["age"] = -5
    customers[39]["city"] = "delhi"
    customers[40]["city"] = "DELHI"
    customers[55]["customer_id"] = customers[54]["customer_id"]  # duplicate primary key
    customers[61]["email"] = "not-an-email"

    # Products: missing price, invalid price/stock, inconsistent category text, duplicate key.
    products[8]["price"] = ""
    products[13]["price"] = -999
    products[21]["stock_quantity"] = -10
    products[31]["category"] = "electronics"
    products[32]["category"] = "ELECTRONICS"
    products[45]["product_id"] = products[44]["product_id"]

    # Orders: missing customer, invalid quantity/amount, inconsistent status, duplicate key,
    # malformed date and orphan foreign keys.
    orders[12]["customer_id"] = ""
    orders[28]["quantity"] = -2
    orders[28]["total_amount"] = -100.00
    orders[49]["order_status"] = "delivered"
    orders[50]["order_status"] = "DELIVERED"
    orders[70]["order_id"] = orders[69]["order_id"]
    orders[91]["order_date"] = "31/31/2025"
    orders[101]["customer_id"] = "C9999"
    orders[111]["product_id"] = "P9999"
    orders[130]["unit_price"] = -50.0

    # Returns: missing reason, negative refund, inconsistent text, duplicate key,
    # return date before order, orphan order reference and invalid status.
    returns[9]["return_reason"] = ""
    returns[19]["refund_amount"] = -250.0
    returns[29]["return_reason"] = "damaged"
    returns[30]["return_reason"] = "DAMAGED"
    returns[39]["return_id"] = returns[38]["return_id"]
    returns[49]["return_date"] = "2020-01-01"
    returns[59]["order_id"] = "O99999"
    returns[69]["return_status"] = "unknown"
    returns[79]["refund_method"] = "upi"

    write_csv("customers.csv", customers)
    write_csv("products.csv", products)
    write_csv("orders.csv", orders)
    write_csv("returns.csv", returns)

    expected = {
        "customers.csv": N_CUSTOMERS,
        "products.csv": N_PRODUCTS,
        "orders.csv": N_ORDERS,
        "returns.csv": N_RETURNS,
    }
    actual = {}
    for filename, count in expected.items():
        with (RAW_DIR / filename).open("r", encoding="utf-8", newline="") as f:
            actual[filename] = sum(1 for _ in csv.DictReader(f))
        assert actual[filename] == count, f"{filename}: expected {count}, got {actual[filename]}"

    assert len({r["order_id"] for r in orders}) < len(orders), "Expected duplicate order ID was not injected"
    assert len({r["return_id"] for r in returns}) < len(returns), "Expected duplicate return ID was not injected"
    print("\nVALIDATION PASSED")
    print(f"Total data rows: {sum(actual.values()):,}")
    print("Expected row counts verified; intentional quality issues are present for cleaning practice.")
    print(f"Output directory: {RAW_DIR}")


if __name__ == "__main__":
    main()
