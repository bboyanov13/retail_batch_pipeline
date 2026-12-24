CREATE TABLE IF NOT EXISTS staging_table (
    order_id VARCHAR(30),
    line_id VARCHAR(30),
    customer_id VARCHAR(30) NOT NULL,
    product_id VARCHAR(30) NOT NULL,
    store_id VARCHAR(30) NOT NULL,
    ordered_at TIMESTAMPTZ,
    quantity BIGINT,
    unit_price NUMERIC(12, 2),
    discount_amount NUMERIC(12, 2),
    run_id BIGINT NOT NULL REFERENCES run_audit(run_id),
    status_order VARCHAR(25) NOT NULL 
        CHECK (status_order IN ('completed', 'returned', 'cancelled')),
    PRIMARY KEY (order_id, line_id)
);