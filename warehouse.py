import pandas as pd
import connector
from sqlalchemy import text


def load_dimensions(conn):
    query = text('''
        INSERT INTO dim_product (product_id)
        SELECT DISTINCT product_id FROM staging_table
        ON CONFLICT (product_id) DO NOTHING;
    ''')
    conn.execute(query)

    query = text('''
        INSERT INTO dim_customer (customer_id)
        SELECT DISTINCT customer_id FROM staging_table
        ON CONFLICT (customer_id) DO NOTHING;
    ''')
    conn.execute(query)

    query = text('''
        INSERT INTO dim_store (store_id, store_name)
        SELECT DISTINCT store_id, 'Unknown' FROM staging_table
        ON CONFLICT (store_id) DO NOTHING;
    ''')
    conn.execute(query)

    query = text('''
            INSERT INTO dim_date (date_, year_, month_, day_)
            SELECT DISTINCT d, EXTRACT(YEAR FROM d), EXTRACT(MONTH FROM d), EXTRACT(DAY FROM d)
            FROM (SELECT (ordered_at AT TIME ZONE 'UTC')::date as d FROM staging_table) t
            ON CONFLICT (date_) DO NOTHING;
    ''')
    conn.execute(query)

    conn.commit()

def load_fact(run_id, conn):
    query = text('''
        INSERT INTO fact_table 
            (order_id, line_id, status, store_id, customer_id, product_id, price, quantity, discount_amount, revenue, date_, run_id)
        SELECT order_id, line_id, status_order, store_id, customer_id, product_id, unit_price, quantity, discount_amount, quantity * unit_price - (quantity * unit_price * discount_amount), (ordered_at AT TIME ZONE 'UTC')::date, run_id
        FROM staging_table
        WHERE run_id = :run_id
        ON CONFLICT (order_id, line_id) DO UPDATE SET
            status = EXCLUDED.status,
            store_id = EXCLUDED.store_id,
            customer_id = EXCLUDED.customer_id,
            product_id = EXCLUDED.product_id,
            price = EXCLUDED.price,
            quantity = EXCLUDED.quantity,
            discount_amount = EXCLUDED.discount_amount,
            revenue = EXCLUDED.revenue,
            date_ = EXCLUDED.date_,
            run_id = EXCLUDED.run_id
    ''')

    conn.execute(query, {'run_id':run_id})
    conn.commit()