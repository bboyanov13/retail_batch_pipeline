CREATE OR REPLACE VIEW daily_completed_order_revenue AS (
    SELECT date_ AS order_date, COUNT(DISTINCT order_id) AS order_count, SUM(revenue) AS revenue
    FROM fact_table
    WHERE status = 'completed'
    GROUP BY date_
    ORDER BY date_
);

CREATE OR REPLACE VIEW distinct_completed_orders AS (
    SELECT COUNT(DISTINCT order_id) AS order_count
    FROM fact_table
    WHERE status = 'completed'
);

CREATE OR REPLACE VIEW average_order_value AS (
    SELECT ROUND(SUM(revenue) / NULLIF(COUNT(DISTINCT order_id), 0), 2) AS average_order_value
    FROM fact_table
    WHERE status = 'completed'
);

CREATE OR REPLACE VIEW top_products_by_sales AS (
    SELECT product_id, SUM(revenue) AS product_revenue, COUNT(DISTINCT order_id) as order_count
    FROM fact_table 
    WHERE status = 'completed'
    GROUP BY product_id
    ORDER BY product_revenue DESC
    LIMIT 10
);

CREATE OR REPLACE VIEW revenue_per_store AS (
    SELECT s.store_id as store_id, ds.store_name as store_name, SUM(revenue) as total_revenue
    FROM fact_table as S
    LEFT JOIN dim_store AS ds
    ON s.store_id = ds.store_id
    WHERE status = 'completed'
    GROUP BY s.store_id, ds.store_name
    ORDER BY total_revenue DESC
);

CREATE OR REPLACE VIEW returns_per_day AS (
    SELECT date_ as orders_date, SUM(revenue) as missed_revenue, 
            COUNT(DISTINCT order_id) as returned_orders
    FROM fact_table 
    WHERE status = 'returned'
    GROUP BY orders_date
    ORDER BY missed_revenue DESC
);