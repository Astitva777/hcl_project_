# Power BI Dashboard Build Guide (`returns_dashboard.pbix`)

Because `.pbix` is a proprietary Power BI Desktop binary format, open Power BI Desktop and follow these exact steps (~15 minutes) to assemble the live interactive dashboard using the pre-cleaned datasets, custom theme, and DAX measures in this folder.

A rendered reference mockup built from the exact cleaned data is available at [`diagrams/dashboard_mockup.png`](../diagrams/dashboard_mockup.png).

---

## Step 1 — Load Data
Choose **one** source:
- **Option A (Fastest — CSV):** `Home → Get Data → Text/CSV` and import from `data/cleaned/`:
  - `customers_cleaned.csv`
  - `products_cleaned.csv`
  - `orders_cleaned.csv`
  - `returns_cleaned.csv`
  - `master_orders_returns.csv`
  - `data_quality_for_powerbi.csv`
- **Option B (Oracle SQL):** `Home → Get Data → Oracle Database`, connect to your schema after running `sql/01_create_tables.sql`–`04_create_views.sql`, and load `vw_orders_returns_master`, `vw_kpi_summary`, `vw_product_return_rates`, `vw_category_return_rates`, `vw_return_reasons`, `vw_monthly_trends`, and `vw_data_quality_issues`.

## Step 2 — Import Theme
`View → Themes → Browse for themes → select powerbi/theme.json`.

## Step 3 — Verify Model Relationships (Star Schema)
In **Model view**:
- `customers_cleaned[customer_id]` **(1)** ──► **(\*)** `orders_cleaned[customer_id]`
- `products_cleaned[product_id]` **(1)** ──► **(\*)** `orders_cleaned[product_id]`
- `orders_cleaned[order_id]` **(1)** ──► **(0..1)** `returns_cleaned[order_id]`
- Add a Calendar table (optional): `DimDate = CALENDAR(DATE(2024,1,1), DATE(2026,12,31))` and link `DimDate[Date] → orders_cleaned[order_date]`.

## Step 4 — Create DAX Measures
1. `Home → Enter Data`, name the table `_Measures` (empty column).
2. Copy each measure from [`measures.dax`](measures.dax) into `_Measures`.
3. Format:
   - Return rates & ratios → **Percentage (`0.00%`)**
   - Monetary amounts → **Currency (`₹ English (India)`)**
   - Counts → **Whole Number (thousands separator)**

## Step 5 — Build the Dashboard Pages

### Page 1: Executive Returns & Refunds Overview
- **Top KPI Row (6 Card visuals):**
  1. `Total Orders`
  2. `Total Returned Orders`
  3. `Overall Order Return Rate %` (subtitle/callout: `Delivered Order Return Rate %`)
  4. `Total Refund Amount`
  5. `Average Refund Amount`
  6. `True Orphan Returns`
- **Header Slicers (dropdown/horizontal):**
  - `Order Date` (`Between` date slicer)
  - `Category` (`products_cleaned[category]`)
  - `Product` (`products_cleaned[product_name]`)
  - `Return Reason` (`returns_cleaned[return_reason]`)
- **Visuals:**
  - *Line & Clustered Column Chart:* `order_month` on X-axis, `Total Refund Amount` (bars), `Overall Order Return Rate %` (line)
  - *Clustered Bar Chart:* Top Return Reasons (`returns_cleaned[return_reason]` vs `Total Return Transactions`, tooltip: `Average Refund Amount`)
  - *Clustered Column Chart:* Category Return Rate (`products_cleaned[category]` vs `Overall Order Return Rate %`, drill-down to `product_name`)
  - *Clustered Column Chart:* Refund Exposure by Category (`products_cleaned[category]` vs `Total Refund Amount`)
  - *Horizontal Bar Chart:* Data Quality Issues (`data_quality_for_powerbi[issue_type]` vs `Total Logged DQ Issues`)

### Page 2: Product & Manual Validation Drill-Down
- **Matrix Visual:** Hierarchy `Category → Product Name`, values: `Total Orders`, `Delivered Orders`, `Total Returned Orders`, `Overall Order Return Rate %`, `Delivered Order Return Rate %`, `Total Refund Amount`, `Refund to Sales %`.
- **Top 10 Highest-Return Products Bar Chart** (visual-level filter: `Total Orders >= 15`).
- **Return Status & Refund Method Stacked Bar Chart.**

### Page 3: Data Quality Audit Report
- KPI cards: `Total Logged DQ Issues`, `True Orphan Returns`, `Parent Quarantined Returns`, `Partial Refund Count`.
- Stacked Bar Chart: `table_name` vs `issue_count` segmented by `severity`.
- Table Visual: load `reports/data_quality_issues_log.csv` showing every raw anomaly, row number, and cleaning action.

## Step 6 — Save
Save the finished file as `powerbi/returns_dashboard.pbix`.
