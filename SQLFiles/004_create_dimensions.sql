CREATE TABLE IF NOT EXISTS dim_customer (
    customer_id VARCHAR(30) PRIMARY KEY
);

CREATE TABLE IF NOT EXISTS dim_product (
    product_id VARCHAR(30) PRIMARY KEY
);

CREATE TABLE IF NOT EXISTS dim_store (
    store_id VARCHAR(30) PRIMARY KEY,
    store_name VARCHAR(255) 
);

CREATE TABLE IF NOT EXISTS dim_date (
    date_ DATE PRIMARY KEY,
    year_ SMALLINT NOT NULL,
    month_ SMALLINT NOT NULL,
    day_ SMALLINT NOT NULL
);

