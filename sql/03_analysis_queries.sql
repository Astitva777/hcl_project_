-- ============================================================================
-- Project:  Product Returns and Refund Analysis (Retail & E-Commerce)
-- Script:   03_analysis_queries.sql
-- Database: Oracle SQL
-- Purpose:  Analytical queries answering all 5 Business Questions,
--           overall KPIs, 5-product manual verification, and Data Quality.
-- ============================================================================

-- ----------------------------------------------------------------------------
-- KPI OVERVIEW (Executive Summary)
-- ----------------------------------------------------------------------------
WITH order_stats AS (
    SELECT
        COUNT(DISTINCT order_id) AS total_orders,
        COUNT(DISTINCT CASE WHEN order_status = 'Delivered' THEN order_id END) AS delivered_orders,
        ROUND(SUM(total_amount), 2) AS total_order_value
    FROM orders
),
return_stats AS (
    SELECT
        COUNT(DISTINCT return_id) AS total_return_txns,
        COUNT(DISTINCT order_id)  AS returned_orders,
        ROUND(SUM(refund_amount), 2) AS total_refund_amount,
        ROUND(AVG(refund_amount), 2) AS avg_refund_amount,
        COUNT(CASE WHEN is_partial_refund = 'Yes' THEN 1 END) AS partial_refund_txns
    FROM returns
),
dq_stats AS (
    SELECT
        COUNT(CASE WHEN issue_type = 'Orphan Return' THEN 1 END) AS true_orphan_returns,
        COUNT(CASE WHEN issue_type = 'Orphan Return (Parent Quarantined)' THEN 1 END) AS parent_quarantined_returns
    FROM data_quality_audit_log
)
SELECT
    o.total_orders,
    o.delivered_orders,
    r.returned_orders,
    r.total_return_txns,
    ROUND(r.returned_orders / NULLIF(o.total_orders, 0) * 100, 2) AS overall_order_return_rate_pct,
    ROUND(r.returned_orders / NULLIF(o.delivered_orders, 0) * 100, 2) AS delivered_return_rate_pct,
    o.total_order_value,
    r.total_refund_amount,
    ROUND(r.total_refund_amount / NULLIF(o.total_order_value, 0) * 100, 2) AS refund_to_sales_pct,
    r.avg_refund_amount,
    r.partial_refund_txns,
    d.true_orphan_returns,
    d.parent_quarantined_returns
FROM order_stats o
CROSS JOIN return_stats r
CROSS JOIN dq_stats d;

-- ----------------------------------------------------------------------------
-- Q1A. Product-wise Return Rates (Top 15 Products)
-- Note: Order-based return rate = (Returned Orders / Total Orders) * 100.
--       Delivered return rate excludes Shipped/Cancelled orders.
--       Refund-to-Sales % measures financial impact separately.
-- ----------------------------------------------------------------------------
SELECT *
FROM (
    SELECT
        p.product_id,
        p.product_name,
        p.category,
        COUNT(DISTINCT o.order_id) AS total_orders,
        COUNT(DISTINCT CASE WHEN o.order_status = 'Delivered' THEN o.order_id END) AS delivered_orders,
        SUM(o.quantity) AS ordered_quantity,
        COUNT(DISTINCT r.order_id) AS returned_orders,
        ROUND(COUNT(DISTINCT r.order_id) / NULLIF(COUNT(DISTINCT o.order_id), 0) * 100, 2) AS order_return_rate_pct,
        ROUND(COUNT(DISTINCT r.order_id) / NULLIF(COUNT(DISTINCT CASE WHEN o.order_status = 'Delivered' THEN o.order_id END), 0) * 100, 2) AS delivered_return_rate_pct,
        ROUND(NVL(SUM(o.total_amount), 0), 2) AS total_order_value,
        ROUND(NVL(SUM(r.refund_amount), 0), 2) AS total_refund_amount,
        ROUND(NVL(SUM(r.refund_amount), 0) / NULLIF(SUM(o.total_amount), 0) * 100, 2) AS refund_to_sales_pct
    FROM products p
    LEFT JOIN orders o  ON p.product_id = o.product_id
    LEFT JOIN returns r ON o.order_id = r.order_id
    GROUP BY p.product_id, p.product_name, p.category
    ORDER BY order_return_rate_pct DESC, returned_orders DESC, total_refund_amount DESC
)
FETCH FIRST 15 ROWS ONLY;

-- ----------------------------------------------------------------------------
-- Q1B. Category-wise Return Rates (All Categories)
-- ----------------------------------------------------------------------------
SELECT
    p.category,
    COUNT(DISTINCT p.product_id) AS unique_products,
    COUNT(DISTINCT o.order_id) AS total_orders,
    COUNT(DISTINCT CASE WHEN o.order_status = 'Delivered' THEN o.order_id END) AS delivered_orders,
    SUM(o.quantity) AS ordered_quantity,
    COUNT(DISTINCT r.order_id) AS returned_orders,
    ROUND(COUNT(DISTINCT r.order_id) / NULLIF(COUNT(DISTINCT o.order_id), 0) * 100, 2) AS order_return_rate_pct,
    ROUND(COUNT(DISTINCT r.order_id) / NULLIF(COUNT(DISTINCT CASE WHEN o.order_status = 'Delivered' THEN o.order_id END), 0) * 100, 2) AS delivered_return_rate_pct,
    ROUND(SUM(o.total_amount), 2) AS total_order_value,
    ROUND(NVL(SUM(r.refund_amount), 0), 2) AS total_refund_amount,
    ROUND(NVL(SUM(r.refund_amount), 0) / NULLIF(SUM(o.total_amount), 0) * 100, 2) AS refund_to_sales_pct,
    ROUND(NVL(SUM(r.refund_amount), 0) / NULLIF(COUNT(DISTINCT r.return_id), 0), 2) AS avg_refund_per_return
FROM products p
JOIN orders o ON p.product_id = o.product_id
LEFT JOIN returns r ON o.order_id = r.order_id
GROUP BY p.category
ORDER BY order_return_rate_pct DESC;

-- ----------------------------------------------------------------------------
-- OBJECTIVE 2: Manual Verification for 5 Selected Products
-- Matches data/cleaned/manual_validation_5_products.csv
-- Replace product_id list if re-run on different seed data.
-- ----------------------------------------------------------------------------
SELECT
    p.product_id,
    p.product_name,
    p.category,
    COUNT(DISTINCT o.order_id) AS total_orders,
    COUNT(DISTINCT CASE WHEN o.order_status = 'Delivered' THEN o.order_id END) AS delivered_orders,
    COUNT(DISTINCT r.order_id) AS returned_orders,
    ROUND(COUNT(DISTINCT r.order_id) / NULLIF(COUNT(DISTINCT o.order_id), 0) * 100, 2) AS order_return_rate_pct,
    ROUND(NVL(SUM(r.refund_amount), 0), 2) AS total_refund_amount
FROM products p
JOIN orders o ON p.product_id = o.product_id
LEFT JOIN returns r ON o.order_id = r.order_id
WHERE p.product_id IN ('P0013', 'P0009', 'P0019', 'P0080', 'P0095')
GROUP BY p.product_id, p.product_name, p.category
ORDER BY order_return_rate_pct DESC;

-- ----------------------------------------------------------------------------
-- Q2. Top 5 Return Reasons (with Rank, Share %, Total & Average Refund)
-- ----------------------------------------------------------------------------
SELECT *
FROM (
    SELECT
        DENSE_RANK() OVER (ORDER BY COUNT(return_id) DESC, SUM(refund_amount) DESC) AS reason_rank,
        return_reason,
        COUNT(return_id) AS return_count,
        ROUND(COUNT(return_id) / SUM(COUNT(return_id)) OVER () * 100, 2) AS pct_of_returns,
        ROUND(SUM(refund_amount), 2) AS total_refund_amount,
        ROUND(AVG(refund_amount), 2) AS avg_refund_amount
    FROM returns
    GROUP BY return_reason
    ORDER BY return_count DESC, total_refund_amount DESC
)
FETCH FIRST 5 ROWS ONLY;

-- ----------------------------------------------------------------------------
-- Q3A. Refund Breakdown by Return Status and Refund Method
-- ----------------------------------------------------------------------------
SELECT
    return_status,
    refund_method,
    COUNT(return_id) AS txn_count,
    ROUND(SUM(refund_amount), 2) AS total_refund_amount,
    ROUND(AVG(refund_amount), 2) AS avg_refund_amount
FROM returns
GROUP BY return_status, refund_method
ORDER BY total_refund_amount DESC;

-- ----------------------------------------------------------------------------
-- Q3B. Top 10 Products by Total Refund Amount
-- ----------------------------------------------------------------------------
SELECT *
FROM (
    SELECT
        p.product_id,
        p.product_name,
        p.category,
        COUNT(r.return_id) AS return_count,
        ROUND(SUM(r.refund_amount), 2) AS total_refund_amount,
        ROUND(AVG(r.refund_amount), 2) AS avg_refund_amount
    FROM returns r
    JOIN orders o   ON r.order_id = o.order_id
    JOIN products p ON o.product_id = p.product_id
    GROUP BY p.product_id, p.product_name, p.category
    ORDER BY total_refund_amount DESC
)
FETCH FIRST 10 ROWS ONLY;

-- ----------------------------------------------------------------------------
-- Q3C. Refund Analysis by Customer City
-- ----------------------------------------------------------------------------
SELECT
    c.city,
    COUNT(DISTINCT o.order_id) AS total_orders,
    COUNT(DISTINCT r.order_id) AS returned_orders,
    ROUND(COUNT(DISTINCT r.order_id) / NULLIF(COUNT(DISTINCT o.order_id), 0) * 100, 2) AS order_return_rate_pct,
    ROUND(NVL(SUM(r.refund_amount), 0), 2) AS total_refund_amount
FROM customers c
JOIN orders o ON c.customer_id = o.customer_id
LEFT JOIN returns r ON o.order_id = r.order_id
GROUP BY c.city
ORDER BY total_refund_amount DESC;

-- ----------------------------------------------------------------------------
-- Q4. Monthly Return & Refund Trends with MoM Change (LAG Window Function)
-- ----------------------------------------------------------------------------
WITH monthly_cohort AS (
    SELECT
        TO_CHAR(o.order_date, 'YYYY-MM') AS year_month,
        COUNT(DISTINCT o.order_id) AS total_orders,
        COUNT(DISTINCT r.order_id) AS returned_orders,
        ROUND(SUM(o.total_amount), 2) AS total_order_value,
        ROUND(NVL(SUM(r.refund_amount), 0), 2) AS cohort_refund_amount,
        ROUND(COUNT(DISTINCT r.order_id) / NULLIF(COUNT(DISTINCT o.order_id), 0) * 100, 2) AS order_return_rate_pct
    FROM orders o
    LEFT JOIN returns r ON o.order_id = r.order_id
    GROUP BY TO_CHAR(o.order_date, 'YYYY-MM')
)
SELECT
    year_month,
    total_orders,
    returned_orders,
    order_return_rate_pct,
    ROUND(order_return_rate_pct - LAG(order_return_rate_pct) OVER (ORDER BY year_month), 2) AS mom_rate_change_pp,
    total_order_value,
    cohort_refund_amount,
    CASE
        WHEN order_return_rate_pct >= AVG(order_return_rate_pct) OVER () + 1.5 * STDDEV(order_return_rate_pct) OVER ()
        THEN 'HIGH ANOMALY'
        ELSE 'Normal'
    END AS spike_flag
FROM monthly_cohort
ORDER BY year_month;

-- ----------------------------------------------------------------------------
-- Q5A. Data Quality Issues Summary (from Audit Log)
-- ----------------------------------------------------------------------------
SELECT
    table_name,
    issue_type,
    severity,
    COUNT(*) AS issue_count
FROM data_quality_audit_log
GROUP BY table_name, issue_type, severity
ORDER BY
    CASE severity WHEN 'Critical' THEN 1 WHEN 'High' THEN 2 WHEN 'Medium' THEN 3 ELSE 4 END,
    issue_count DESC;

-- ----------------------------------------------------------------------------
-- Q5B. Quarantined Records & Orphan Returns Inspection
-- ----------------------------------------------------------------------------
SELECT
    table_name,
    raw_row_number,
    record_id,
    quarantine_reason
FROM data_quality_quarantine
ORDER BY table_name, raw_row_number;

-- Verify ZERO orphan returns remain in the cleaned RETURNS fact table
SELECT r.return_id, r.order_id
FROM returns r
LEFT JOIN orders o ON r.order_id = o.order_id
WHERE o.order_id IS NULL;

-- ----------------------------------------------------------------------------
-- Q5C. Partial Refunds & Repeated Returns Check
-- ----------------------------------------------------------------------------
SELECT
    is_partial_refund,
    COUNT(*) AS return_count,
    ROUND(AVG(refund_ratio_pct), 2) AS avg_refund_ratio_pct,
    ROUND(SUM(refund_amount), 2) AS total_refund_amount
FROM returns
GROUP BY is_partial_refund;

-- Repeated returns by order_id (should return 0 rows in clean baseline)
SELECT order_id, COUNT(*) AS return_count
FROM returns
GROUP BY order_id
HAVING COUNT(*) > 1;

-- Repeated returns by product_id (products returned across multiple orders)
SELECT *
FROM (
    SELECT
        p.product_id,
        p.product_name,
        p.category,
        COUNT(r.return_id) AS total_returns_for_product,
        ROUND(SUM(r.refund_amount), 2) AS total_refund_amount
    FROM returns r
    JOIN orders o   ON r.order_id = o.order_id
    JOIN products p ON o.product_id = p.product_id
    GROUP BY p.product_id, p.product_name, p.category
    HAVING COUNT(r.return_id) > 1
    ORDER BY total_returns_for_product DESC, total_refund_amount DESC
)
FETCH FIRST 10 ROWS ONLY;
