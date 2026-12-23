# Product Returns and Refund Analysis

**Domain:** Retail & E-Commerce  
**Project Level:** B.Tech 2nd Year – Data Analytics Project  
**Tech Stack:** Python (Pandas, NumPy, Matplotlib, ReportLab) • Oracle SQL • Power BI • Excel/CSV • GitHub

An auditable, end-to-end analytics pipeline that takes raw e-commerce transaction data containing realistic data-quality anomalies, cleans and integrates it in **Python**, loads and queries it in **Oracle SQL**, and visualizes executive KPIs, return drivers, monthly trends, and data-quality impact in **Power BI**.

---

## Executive KPI Snapshot (Cleaned Dataset)

| KPI | Value | Notes |
| --- | ---: | --- |
| **Total Orders (Cleaned)** | **1,972** | 2,000 raw − 28 quarantined |
| **Delivered Orders** | **1,619** | Eligible return pool |
| **Total Returned Orders** | **588** | 600 raw − 12 quarantined |
| **Overall Order Return Rate** | **29.82%** | `(588 / 1,972) × 100` |
| **Delivered-Order Return Rate** | **36.32%** | `(588 / 1,619) × 100` |
| **Total Order Value** | **₹12,57,77,860.85** | ₹12.58 Cr |
| **Total Refund Amount** | **₹2,79,57,609.14** | ₹2.80 Cr (**22.23%** of order value) |
| **Average Refund per Return** | **₹47,546.95** | Mean refund ratio: **74.10%** of order total |
| **Avg. Days to Return** | **16.34 days** | `return_date - order_date` |
| **Logged Data-Quality Issues** | **63** | All logged in CSV, PDF & Oracle audit table |
| **True Orphan Returns** | **2** | `R00060 → O99999`, `R00286 → O00071` |
| **Parent-Quarantined Returns** | **7** | Linked to invalid/quarantined orders |

> **Methodological Note (Important for Viva):** The provided raw `returns.csv` records `refund_amount` rather than a `return_quantity` column. Instead of fabricating a quantity, return rates are reported transparently on an **order basis** (`Returned Orders / Total Orders`), alongside **delivered-order return rate** and **refund-to-sales ratio** (`Total Refund / Total Order Value`).

---

## Key Visuals

### Power BI Dashboard Reference Layout (Rendered from Cleaned Data)
![Dashboard Mockup](diagrams/dashboard_mockup.png)

### Relational ER Diagram & Audit Schema
![ER Diagram](diagrams/er_diagram.png)

---

## Summary Findings (Answering All 5 Business Questions)

### Q1. Highest-Return Categories & Products
| Category | Unique Products | Orders | Delivered | Returned | Order Return Rate | Delivered Return Rate | Total Refund (₹) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Fashion** | 18 | 339 | 284 | 111 | **32.74%** | 39.08% | ₹57,10,316.48 |
| **Books** | 18 | 349 | 279 | 114 | **32.66%** | 40.86% | ₹51,10,743.39 |
| **Sports** | 14 | 274 | 225 | 85 | **31.02%** | 37.78% | ₹41,33,880.47 |
| **Beauty** | 13 | 243 | 205 | 75 | **30.86%** | 36.59% | ₹26,72,215.76 |
| **Home** | 18 | 382 | 314 | 103 | **26.96%** | 32.80% | **₹61,58,374.39** |
| **Electronics** | 18 | 385 | 312 | 100 | **25.97%** | 32.05% | ₹41,72,078.65 |

### Q2. Top 5 Customer Return Reasons
| Rank | Return Reason | Returns | Share % | Total Refund (₹) | Avg Refund (₹) |
| ---: | --- | ---: | ---: | ---: | ---: |
| 1 | **Not As Described** | 108 | 18.37% | ₹51,84,768.46 | ₹48,007.12 |
| 2 | **Late Delivery** | 106 | 18.03% | ₹47,91,991.18 | ₹45,207.46 |
| 3 | **Size Issue** | 102 | 17.35% | ₹55,79,256.50 | ₹54,698.59 |
| 4 | **Damaged** | 95 | 16.16% | ₹42,79,900.02 | ₹45,051.58 |
| 5 | **Wrong Item** | 89 | 15.14% | ₹43,28,195.39 | ₹48,631.41 |

*(6th: `Changed Mind` — 87 returns, 14.80%; 7th: `Unknown` — 1 imputed blank reason, 0.17%)*

### Q3. Refund Exposure
- **Total Refund Amount:** ₹2,79,57,609.14 (**22.23%** of ₹12.58 Cr cleaned order value).
- **Highest Refund Category:** **Home** (₹61,58,374.39; avg ₹59,790.04 per return).
- **Partial Refunds:** All 588 cleaned returns (**100%**) refunded less than the exact order total (uniformly sampled 50%–100%, mean **74.10%**, min 50.01%, max 99.81%).

### Q4. Monthly Return & Refund Trends
- Active order months: **Jan 2024 – Oct 2026** (34 months, mean cohort return rate **29.78%**, std **5.93%**).
- **High-rate spike months (> 38.67%, mean + 1.5σ):** `2025-02` (**44.19%**, 19/43 orders) and `2025-03` (**40.35%**, 23/57 orders).
- **Lowest return month:** `2025-05` (**15.09%**, 8/53 orders).

### Q5. Data-Quality Audit Summary (Before vs After)
| Table | Raw Rows | Cleaned Rows | Quarantined | Retention % | Raw Dup PKs | Clean Dup PKs | Total Issues Logged |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Customers** | 500 | 499 | 1 | 99.80% | 1 | 0 | 9 |
| **Products** | 100 | 99 | 1 | 99.00% | 1 | 0 | 6 |
| **Orders** | 2,000 | 1,972 | 28 | 98.60% | 1 | 0 | 31 |
| **Returns** | 600 | 588 | 12 | 98.00% | 1 | 0 | 17 |
| **Total** | **3,200** | **3,158** | **42** | **98.69%** | **4** | **0** | **63** |

**Key Viva Discovery — Cascading Orphan Keys:**  
Because `01_generate_data.py` injects duplicate PKs by overwriting existing IDs in place:
- `customers[55]` overwrote `C0056 → C0055` → **3 orders** referencing `C0056` became orphan FKs (plus explicit `C9999`: 1 order).
- `products[45]` overwrote `P0046 → P0045` → **18 orders** referencing `P0046` became orphan FKs (plus explicit `P9999`: 1 order).
- `orders[70]` overwrote `O00071 → O00070` → **1 return (`R00286`)** referencing `O00071` became a second true orphan return (alongside explicit `R00060 → O99999`).

All 42 rejected rows and 63 anomalies are preserved in `data/cleaned/quarantined_records.csv`, `reports/data_quality_issues_log.csv`, and Oracle's audit tables.

---

## Objective 2 — Manual Verification (5 Selected Products)

Verified identically in Python (`data/cleaned/manual_validation_5_products.csv`) and Oracle SQL (`sql/03_analysis_queries.sql`):

| Product ID | Product Name | Category | Total Orders | Delivered | Returned | Manual Formula | Total Refund (₹) |
| --- | --- | --- | ---: | ---: | ---: | --- | ---: |
| `P0013` | Sports Product 013 | Sports | 23 | 19 | 12 | `(12 / 23) × 100 = 52.17%` | ₹7,16,606.50 |
| `P0009` | Electronics Product 009 | Electronics | 19 | 17 | 9 | `(9 / 19) × 100 = 47.37%` | ₹69,266.29 |
| `P0019` | Books Product 019 | Books | 30 | 27 | 14 | `(14 / 30) × 100 = 46.67%` | ₹1,47,545.78 |
| `P0080` | Fashion Product 080 | Fashion | 20 | 16 | 9 | `(9 / 20) × 100 = 45.00%` | ₹8,88,797.40 |
| `P0095` | Home Product 095 | Home | 20 | 17 | 2 | `(2 / 20) × 100 = 10.00%` | ₹15,402.93 |

---

## Repository Structure

```text
hcl-project/
├── data/
│   ├── raw/                        # Exact synthetic CSVs generated by 01_generate_data.py
│   └── cleaned/                    # Cleaned tables, quarantined rows, merged & summary CSVs
├── src/
│   ├── 01_generate_data.py         # Provided synthetic dataset generator (seed=42)
│   ├── 02_data_cleaning.py         # Pandas cleaning + full audit logging & quarantine
│   ├── 03_data_merging.py          # Integration, KPI snapshot & 5-product validation
│   ├── 04_generate_sql_inserts.py  # Generates Oracle INSERT script & SQL*Loader .ctl files
│   └── 05_generate_visuals_and_reports.py  # ER diagram, charts, mockup & PDF reports
├── notebooks/
│   └── exploratory_analysis.ipynb  # Interactive EDA & verification notebook
├── sql/
│   ├── 01_create_tables.sql        # Oracle DDL (PK/FK/CHECK constraints + audit tables)
│   ├── 02_load_data.sql            # Executable Oracle INSERT script (3,302 lines)
│   ├── 03_analysis_queries.sql     # Q1–Q5 analytical queries + 5-product check
│   ├── 04_create_views.sql         # Power BI-ready Oracle SQL views
│   └── sqlldr/                     # Optional SQL*Loader control files (.ctl)
├── powerbi/
│   ├── README_PowerBI_Setup.md     # Step-by-step build guide for returns_dashboard.pbix
│   ├── measures.dax                # Complete copy-paste DAX measures library
│   └── theme.json                  # Custom Power BI executive theme
├── reports/
│   ├── problem_statement_and_kpis.pdf
│   ├── data_quality_report.pdf
│   ├── data_quality_report.csv
│   ├── data_quality_issues_log.csv
│   ├── data_quality_summary.csv
│   └── business_insights.pdf
├── diagrams/
│   ├── er_diagram.png
│   ├── dashboard_mockup.png
│   └── charts/                     # 6 analytical PNG charts
├── requirements.txt
└── README.md
```

---

## How to Run End-to-End

### 1. Python Pipeline
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe src\01_generate_data.py
.\.venv\Scripts\python.exe src\02_data_cleaning.py
.\.venv\Scripts\python.exe src\03_data_merging.py
.\.venv\Scripts\python.exe src\04_generate_sql_inserts.py
.\.venv\Scripts\python.exe src\05_generate_visuals_and_reports.py
```

### 2. Oracle SQL (SQL Developer / SQL*Plus / Live SQL)
Run in order:
1. `sql/01_create_tables.sql`
2. `sql/02_load_data.sql`
3. `sql/04_create_views.sql`
4. `sql/03_analysis_queries.sql`

*(For bulk loading via SQL*Loader instead of `INSERT` statements, `.ctl` files are provided in `sql/sqlldr/`.)*

### 3. Power BI Dashboard (`returns_dashboard.pbix`)
Open **Power BI Desktop** and follow [`powerbi/README_PowerBI_Setup.md`](powerbi/README_PowerBI_Setup.md) using `powerbi/theme.json`, `powerbi/measures.dax`, and `data/cleaned/` (or your Oracle views). Save the finished file as `powerbi/returns_dashboard.pbix`.

---

## Deliverables Checklist
- [x] Problem Statement & KPI Definitions (`reports/problem_statement_and_kpis.pdf`)
- [x] ER Diagram / Star Schema (`diagrams/er_diagram.png`)
- [x] Synthetic Data Generation Script (`src/01_generate_data.py`)
- [x] Python Cleaning, Merging & EDA Notebook (`src/02_data_cleaning.py`, `src/03_data_merging.py`, `notebooks/exploratory_analysis.ipynb`)
- [x] Oracle SQL DDL, Data Loading, Analysis Queries & Views (`sql/*.sql`)
- [x] Data Quality Report (`reports/data_quality_report.pdf`, `reports/data_quality_report.csv`)
- [x] Business Insights Summary (`reports/business_insights.pdf`)
- [x] Power BI Kit (theme, DAX measures, setup guide, live mockup)
- [ ] Power BI binary (`powerbi/returns_dashboard.pbix`) — assemble & save in Power BI Desktop
- [ ] GitHub repository URL & demonstration video — publish & record for final submission
