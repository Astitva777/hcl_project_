-- ============================================================================
-- Project:  Product Returns and Refund Analysis (Retail & E-Commerce)
-- Script:   01_create_tables.sql
-- Database: Oracle SQL (19c / 21c / 23ai / Live SQL compatible)
-- Purpose:  Drop & recreate normalized Star/Snowflake schema tables with
--           Primary Keys, Foreign Keys, CHECK constraints, indexes, and
--           Data Quality Audit / Quarantine tables.
-- ============================================================================

-- Safe cleanup (uncomment on re-runs if tables already exist)
BEGIN EXECUTE IMMEDIATE 'DROP TABLE returns CASCADE CONSTRAINTS'; EXCEPTION WHEN OTHERS THEN IF SQLCODE != -942 THEN RAISE; END IF; END;
/
BEGIN EXECUTE IMMEDIATE 'DROP TABLE orders CASCADE CONSTRAINTS'; EXCEPTION WHEN OTHERS THEN IF SQLCODE != -942 THEN RAISE; END IF; END;
/
BEGIN EXECUTE IMMEDIATE 'DROP TABLE products CASCADE CONSTRAINTS'; EXCEPTION WHEN OTHERS THEN IF SQLCODE != -942 THEN RAISE; END IF; END;
/
BEGIN EXECUTE IMMEDIATE 'DROP TABLE customers CASCADE CONSTRAINTS'; EXCEPTION WHEN OTHERS THEN IF SQLCODE != -942 THEN RAISE; END IF; END;
/
BEGIN EXECUTE IMMEDIATE 'DROP TABLE data_quality_quarantine CASCADE CONSTRAINTS'; EXCEPTION WHEN OTHERS THEN IF SQLCODE != -942 THEN RAISE; END IF; END;
/
BEGIN EXECUTE IMMEDIATE 'DROP TABLE data_quality_audit_log CASCADE CONSTRAINTS'; EXCEPTION WHEN OTHERS THEN IF SQLCODE != -942 THEN RAISE; END IF; END;
/

-- ----------------------------------------------------------------------------
-- 1. Dimension Table: CUSTOMERS
-- ----------------------------------------------------------------------------
CREATE TABLE customers (
    customer_id    VARCHAR2(10)   NOT NULL,
    customer_name  VARCHAR2(100)  NOT NULL,
    gender         VARCHAR2(20),
    age            NUMBER(3),
    city           VARCHAR2(60)   NOT NULL,
    signup_date    DATE           NOT NULL,
    email          VARCHAR2(120),
    CONSTRAINT pk_customers PRIMARY KEY (customer_id),
    CONSTRAINT chk_cust_age CHECK (age BETWEEN 18 AND 100)
);

COMMENT ON TABLE customers IS 'Cleaned customer dimension table (invalid emails set to NULL, missing cities imputed as Unknown).';

-- ----------------------------------------------------------------------------
-- 2. Dimension Table: PRODUCTS
-- ----------------------------------------------------------------------------
CREATE TABLE products (
    product_id      VARCHAR2(10)   NOT NULL,
    product_name    VARCHAR2(120)  NOT NULL,
    category        VARCHAR2(60)   NOT NULL,
    price           NUMBER(10, 2)  NOT NULL,
    stock_quantity  NUMBER(8)      NOT NULL,
    CONSTRAINT pk_products PRIMARY KEY (product_id),
    CONSTRAINT chk_prod_price CHECK (price > 0),
    CONSTRAINT chk_prod_stock CHECK (stock_quantity >= 0)
);

COMMENT ON TABLE products IS 'Cleaned product catalog dimension table.';

-- ----------------------------------------------------------------------------
-- 3. Fact Table: ORDERS
-- ----------------------------------------------------------------------------
CREATE TABLE orders (
    order_id        VARCHAR2(10)   NOT NULL,
    customer_id     VARCHAR2(10)   NOT NULL,
    product_id      VARCHAR2(10)   NOT NULL,
    order_date      DATE           NOT NULL,
    quantity        NUMBER(6)      NOT NULL,
    unit_price      NUMBER(10, 2)  NOT NULL,
    payment_method  VARCHAR2(40)   NOT NULL,
    order_status    VARCHAR2(20)   NOT NULL,
    total_amount    NUMBER(12, 2)  NOT NULL,
    CONSTRAINT pk_orders PRIMARY KEY (order_id),
    CONSTRAINT fk_orders_customer FOREIGN KEY (customer_id) REFERENCES customers (customer_id),
    CONSTRAINT fk_orders_product  FOREIGN KEY (product_id)  REFERENCES products (product_id),
    CONSTRAINT chk_orders_qty     CHECK (quantity > 0),
    CONSTRAINT chk_orders_price   CHECK (unit_price > 0),
    CONSTRAINT chk_orders_total   CHECK (total_amount > 0),
    CONSTRAINT chk_orders_status  CHECK (order_status IN ('Delivered', 'Shipped', 'Cancelled'))
);

COMMENT ON TABLE orders IS 'Cleaned order transactions fact table.';

-- ----------------------------------------------------------------------------
-- 4. Fact Table: RETURNS
-- ----------------------------------------------------------------------------
CREATE TABLE returns (
    return_id                VARCHAR2(10)   NOT NULL,
    order_id                 VARCHAR2(10)   NOT NULL,
    return_date              DATE           NOT NULL,
    return_reason            VARCHAR2(80)   NOT NULL,
    refund_amount            NUMBER(12, 2)  NOT NULL,
    return_status            VARCHAR2(20)   NOT NULL,
    refund_method            VARCHAR2(40)   NOT NULL,
    is_partial_refund        VARCHAR2(3)    NOT NULL,
    refund_ratio_pct         NUMBER(6, 2),
    returns_for_order_count  NUMBER(4)      DEFAULT 1 NOT NULL,
    CONSTRAINT pk_returns PRIMARY KEY (return_id),
    CONSTRAINT fk_returns_order   FOREIGN KEY (order_id) REFERENCES orders (order_id),
    CONSTRAINT chk_ret_refund     CHECK (refund_amount >= 0),
    CONSTRAINT chk_ret_status     CHECK (return_status IN ('Refunded', 'Approved', 'Pending', 'Rejected', 'Unknown')),
    CONSTRAINT chk_ret_partial    CHECK (is_partial_refund IN ('Yes', 'No')),
    CONSTRAINT chk_ret_ratio      CHECK (refund_ratio_pct >= 0),
    CONSTRAINT chk_ret_count      CHECK (returns_for_order_count >= 1)
);

COMMENT ON TABLE returns IS 'Cleaned product return & refund fact table. Note: raw dataset tracks refund_amount rather than return_quantity; partial refunds are flagged via is_partial_refund.';

-- ----------------------------------------------------------------------------
-- 5. Audit Tables: DATA QUALITY QUARANTINE & ISSUE LOG
-- ----------------------------------------------------------------------------
CREATE TABLE data_quality_quarantine (
    quarantine_id      NUMBER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    table_name         VARCHAR2(30)   NOT NULL,
    raw_row_number     NUMBER(8),
    record_id          VARCHAR2(20),
    quarantine_reason  VARCHAR2(500)  NOT NULL,
    raw_payload_json   VARCHAR2(2000)
);

CREATE TABLE data_quality_audit_log (
    audit_id        NUMBER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    table_name      VARCHAR2(30)   NOT NULL,
    raw_row_number  NUMBER(8),
    record_id       VARCHAR2(20),
    column_name     VARCHAR2(50)   NOT NULL,
    issue_type      VARCHAR2(80)   NOT NULL,
    raw_value       VARCHAR2(500),
    action_taken    VARCHAR2(300)  NOT NULL,
    cleaned_value   VARCHAR2(500),
    severity        VARCHAR2(20)   NOT NULL
);

-- ----------------------------------------------------------------------------
-- 6. Performance Indexes for Analytical Joins & Power BI Filtering
-- ----------------------------------------------------------------------------
CREATE INDEX idx_orders_customer_id ON orders (customer_id);
CREATE INDEX idx_orders_product_id  ON orders (product_id);
CREATE INDEX idx_orders_order_date  ON orders (order_date);
CREATE INDEX idx_orders_status      ON orders (order_status);
CREATE INDEX idx_returns_order_id   ON returns (order_id);
CREATE INDEX idx_returns_date       ON returns (return_date);
CREATE INDEX idx_returns_reason     ON returns (return_reason);
CREATE INDEX idx_products_category  ON products (category);
CREATE INDEX idx_customers_city     ON customers (city);

PROMPT Schema created successfully: customers, products, orders, returns, data_quality_quarantine, data_quality_audit_log.
