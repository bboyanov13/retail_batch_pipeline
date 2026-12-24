CREATE TABLE IF NOT EXISTS fact_table (
    order_id VARCHAR(30) NOT NULL,
    line_id VARCHAR(30) NOT NULL,
    status VARCHAR(30) NOT NULL
        CHECK (status IN ('completed', 'returned', 'cancelled')),
    store_id VARCHAR(30) NOT NULL REFERENCES dim_store(store_id),
    customer_id VARCHAR(30) NOT NULL REFERENCES dim_customer(customer_id),
    product_id VARCHAR(30) NOT NULL REFERENCES dim_product(product_id),
    price NUMERIC(12, 2) NOT NULL,
    quantity BIGINT NOT NULL,
    discount_amount NUMERIC(12, 2) NOT NULL,
    revenue NUMERIC(12, 2) NOT NULL, 
    date_ DATE NOT NULL REFERENCES dim_date(date_),
    run_id BIGINT NOT NULL REFERENCES run_audit(run_id),
    PRIMARY KEY (order_id, line_id) 
    ); 
