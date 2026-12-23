-- ============================================================================
-- Project:  Product Returns and Refund Analysis (Retail & E-Commerce)
-- Script:   04_create_views.sql
-- Database: Oracle SQL
-- Purpose:  Reusable Power BI-ready analytical views.
-- ============================================================================

CREATE OR REPLACE VIEW vw_orders_returns_master AS
SELECT
    o.order_id,
    o.customer_id,
    c.customer_name,
    c.gender,
    c.age,
    c.city,
    o.product_id,
    p.product_name,
    p.category,
    p.price AS catalog_price,
    o.order_date,
    TO_CHAR(o.order_date, 'YYYY-MM') AS order_month,
    o.quantity,
    o.unit_price,
    o.payment_method,
    o.order_status,
    o.total_amount,
    CASE WHEN o.order_status = 'Delivered' THEN 1 ELSE 0 END AS is_delivered,
    r.return_id,
    r.return_date,
    CASE WHEN r.return_date IS NOT NULL THEN TO_CHAR(r.return_date, 'YYYY-MM') END AS return_month,
    r.return_reason,
    NVL(r.refund_amount, 0) AS refund_amount,
    r.return_status,
    r.refund_method,
    r.is_partial_refund,
    r.refund_ratio_pct,
    CASE WHEN r.return_id IS NOT NULL THEN 1 ELSE 0 END AS is_returned,
    CASE WHEN r.return_date IS NOT NULL THEN (r.return_date - o.order_date) END AS days_to_return
FROM orders o
JOIN customers c ON o.customer_id = c.customer_id
JOIN products p  ON o.product_id = p.product_id
LEFT JOIN returns r ON o.order_id = r.order_id;

CREATE OR REPLACE VIEW vw_kpi_summary AS
SELECT
    (SELECT COUNT(DISTINCT order_id) FROM orders) AS total_orders,
    (SELECT COUNT(DISTINCT order_id) FROM orders WHERE order_status = 'Delivered') AS delivered_orders,
    (SELECT COUNT(DISTINCT order_id) FROM returns) AS total_returned_orders,
    (SELECT COUNT(DISTINCT return_id) FROM returns) AS total_return_transactions,
    ROUND(
        (SELECT COUNT(DISTINCT order_id) FROM returns) /
        NULLIF((SELECT COUNT(DISTINCT order_id) FROM orders), 0) * 100, 2
    ) AS overall_order_return_rate_pct,
    ROUND(
        (SELECT COUNT(DISTINCT order_id) FROM returns) /
        NULLIF((SELECT COUNT(DISTINCT order_id) FROM orders WHERE order_status = 'Delivered'), 0) * 100, 2
    ) AS delivered_return_rate_pct,
    (SELECT ROUND(SUM(total_amount), 2) FROM orders) AS total_order_value,
    (SELECT ROUND(SUM(refund_amount), 2) FROM returns) AS total_refund_amount,
    (SELECT ROUND(AVG(refund_amount), 2) FROM returns) AS avg_refund_amount,
    (SELECT COUNT(*) FROM data_quality_audit_log WHERE issue_type = 'Orphan Return') AS true_orphan_returns,
    (SELECT COUNT(*) FROM returns WHERE is_partial_refund = 'Yes') AS partial_refund_count
FROM dual;

CREATE OR REPLACE VIEW vw_product_return_rates AS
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
    ROUND(NVL(SUM(r.refund_amount), 0) / NULLIF(SUM(o.total_amount), 0) * 100, 2) AS refund_to_sales_pct,
    ROUND(NVL(SUM(r.refund_amount), 0) / NULLIF(COUNT(DISTINCT r.return_id), 0), 2) AS avg_refund_per_return
FROM products p
LEFT JOIN orders o  ON p.product_id = o.product_id
LEFT JOIN returns r ON o.order_id = r.order_id
GROUP BY p.product_id, p.product_name, p.category;

CREATE OR REPLACE VIEW vw_category_return_rates AS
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
GROUP BY p.category;

CREATE OR REPLACE VIEW vw_return_reasons AS
SELECT
    DENSE_RANK() OVER (ORDER BY COUNT(return_id) DESC, SUM(refund_amount) DESC) AS reason_rank,
    return_reason,
    COUNT(return_id) AS return_count,
    ROUND(COUNT(return_id) / SUM(COUNT(return_id)) OVER () * 100, 2) AS pct_of_returns,
    ROUND(SUM(refund_amount), 2) AS total_refund_amount,
    ROUND(AVG(refund_amount), 2) AS avg_refund_amount
FROM returns
GROUP BY return_reason;

CREATE OR REPLACE VIEW vw_monthly_trends AS
SELECT
    TO_CHAR(o.order_date, 'YYYY-MM') AS year_month,
    COUNT(DISTINCT o.order_id) AS total_orders,
    COUNT(DISTINCT CASE WHEN o.order_status = 'Delivered' THEN o.order_id END) AS delivered_orders,
    COUNT(DISTINCT r.order_id) AS cohort_returned_orders,
    ROUND(COUNT(DISTINCT r.order_id) / NULLIF(COUNT(DISTINCT o.order_id), 0) * 100, 2) AS order_return_rate_pct,
    ROUND(SUM(o.total_amount), 2) AS total_order_value,
    ROUND(NVL(SUM(r.refund_amount), 0), 2) AS cohort_refund_amount
FROM orders o
LEFT JOIN returns r ON o.order_id = r.order_id
GROUP BY TO_CHAR(o.order_date, 'YYYY-MM');

CREATE OR REPLACE VIEW vw_data_quality_issues AS
SELECT
    table_name,
    issue_type,
    severity,
    COUNT(*) AS issue_count
FROM data_quality_audit_log
GROUP BY table_name, issue_type, severity;

PROMPT Views created successfully.
