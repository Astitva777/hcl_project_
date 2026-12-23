LOAD DATA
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
