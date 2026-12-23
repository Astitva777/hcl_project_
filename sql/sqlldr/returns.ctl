LOAD DATA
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
