LOAD DATA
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
