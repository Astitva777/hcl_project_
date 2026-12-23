LOAD DATA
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
