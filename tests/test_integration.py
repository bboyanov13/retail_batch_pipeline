import csv
from decimal import Decimal
from datetime import date
from sqlalchemy import text
from connector import get_db
from helpers import create_row, write_csv, run_ingest, run_backfiller, count, audit_statuses, view_rows, snapshot

def test_clean_file(incoming):
    write_csv(incoming / 'sales_data_for_2025-01-01.csv', 
              [create_row(store_id=40), create_row(store_id=50, line_id=2), create_row(store_id=60, line_id=3),
               create_row(store_id=70, line_id=4), create_row(store_id=80, line_id=5)
               ])

    result = run_ingest(incoming, '2025-01-01')
    assert result.returncode == 0, result.stderr
    assert count('staging_table') == 5
    assert count('quarantine_table') == 0
    assert count('fact_table') == 5
    assert audit_statuses() == ['success']

def test_duplicate_file(incoming):
    write_csv(incoming / 'sales_data_for_2025-01-01.csv', [create_row()])

    first_result = run_ingest(incoming, '2025-01-01')
    assert first_result.returncode == 0, first_result.stderr

    second_result = run_ingest(incoming, '2025-01-01')
    assert second_result.returncode == 20, second_result.stderr
    assert count('staging_table') == 1
    assert count('quarantine_table') == 0
    assert count('fact_table') == 1

    assert audit_statuses() == ['success', 'skipped']

def test_corrected_file(incoming):
    write_csv(incoming / 'sales_data_for_2025-01-01.csv', 
              [create_row(), create_row(line_id='2'), create_row(line_id='3')])
    first_result = run_ingest(incoming, '2025-01-01')
    assert first_result.returncode == 0, first_result.stderr

    write_csv(incoming / 'sales_data_for_2025-01-01.csv', 
              [create_row(), create_row(line_id='2', quantity='15'), create_row(line_id='3')])
    result = run_ingest(incoming, '2025-01-01')
    assert result.returncode == 0, result.stderr
    assert count('staging_table') == 3
    assert count('quarantine_table') == 0
    assert count('fact_table') == 3
    with get_db() as conn:
        qty = conn.execute(text('SELECT quantity FROM fact_table WHERE line_id=:line_id'), {'line_id':'2'}).scalar_one()
        rows = conn.execute(text('SELECT line_id, run_id FROM fact_table ORDER BY line_id')).all()
    assert qty == 15
    assert rows == [('1', 1), ('2', 2), ('3', 1)]

    assert audit_statuses() == ['success', 'success']

def test_over_rejection_threshold(incoming):
    write_csv(incoming / 'sales_data_for_2025-01-01.csv', 
              [create_row(), create_row(line_id=2, quantity='9999'), create_row(line_id=3, discount_amount='1')])
    result = run_ingest(incoming, '2025-01-01')
    assert result.returncode == 27, result.stderr
    assert count('staging_table') == 0
    assert count('quarantine_table') == 0
    assert count('fact_table') == 0
    with get_db() as conn:
        reason = conn.execute(text('SELECT error_message FROM run_audit WHERE run_id = 1')).scalar_one()
    assert reason == 'rejection_rate > 50%: (2 of 3 rows)'

    assert audit_statuses() == ['failed']

def test_just_at_rejection_threshold(incoming):
    write_csv(incoming / 'sales_data_for_2025-01-01.csv', 
              [create_row(), create_row(line_id='2'), 
               create_row(line_id='3', quantity='9999'), 
               create_row(line_id='4', discount_amount='1')
               ])
    result = run_ingest(incoming, '2025-01-01')
    assert result.returncode == 0, result.stderr
    assert count('staging_table') == 2
    assert count('quarantine_table') == 2
    assert count('fact_table') == 2

    assert audit_statuses() == ['success']

def test_late_arriving_files(incoming):
    write_csv(incoming / 'sales_data_for_2025-01-02.csv', 
              [create_row(ordered_at= '2025-01-02 12:00:00'), 
               create_row(ordered_at= '2025-01-02 13:00:00', line_id='2'), 
               create_row(ordered_at= '2025-01-02 14:00:00', line_id='3')
               ])
    first_result = run_ingest(incoming, '2025-01-02')
    assert first_result.returncode == 0, first_result.stderr

    write_csv(incoming / 'sales_data_for_2025-01-01.csv', 
              [create_row(order_id='ORD1001'), create_row(order_id='ORD1001', line_id='2'), 
               create_row(order_id='ORD1001', line_id='3')])
    second_result = run_ingest(incoming, '2025-01-01')
    assert second_result.returncode == 0, second_result.stderr

    with get_db() as conn:
        result = sorted(conn.execute(text('SELECT line_id, run_id FROM fact_table')).all(), key=lambda x:(x[1], x[0]))
    assert result == [('1', 1), ('2', 1), ('3', 1), ('1', 2), ('2', 2), ('3', 2)] 
    assert count('fact_table') == 6

    assert audit_statuses() == ['success', 'success']

def test_conflicting_dupes(incoming):
    write_csv(incoming / 'sales_data_for_2025-01-01.csv', 
              [create_row(), create_row(quantity='10'), 
               create_row(line_id='2'), create_row(line_id='3'), 
               create_row(order_id='ORD1001', line_id='1')
               ])
    result = run_ingest(incoming, '2025-01-01')
    assert result.returncode == 0, result.stderr
    assert count('staging_table') == 3
    assert count('quarantine_table') == 2
    assert count('fact_table') == 3
    with get_db() as conn:
        reasons = conn.execute(text('SELECT reason FROM quarantine_table')).scalars().all()
        conflict_row_check = conn.execute(text("SELECT order_id FROM fact_table WHERE (order_id = 'ORD1000' AND line_id = '1')")).all()
    assert reasons == ['conflicting_dupe', 'conflicting_dupe']
    assert conflict_row_check == []
    assert audit_statuses() == ['success']

def test_bad_schema(incoming): 
    path = incoming / 'sales_data_for_2025-01-01.csv'
    row = {'order_id': 'ORD1000',
           'line_id': '1', 
           'customer_id': '17',
           'product_id': '25', 'store_id': '40',
           'ordered_at': '2025-01-01 00:00:00', 
           'discount_amount': '0.05', 
           'status': 'completed',
           'unit_price': '107.1'}
    with path.open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=['order_id', 'store_id', 'line_id', 'customer_id', 'product_id', 'ordered_at', 'discount_amount', 'unit_price', 'status'])
        writer.writeheader()
        writer.writerows([row])
    result = run_ingest(incoming, '2025-01-01')
    assert result.returncode == 25, result.stderr
    with get_db() as conn:
        reason = conn.execute(text('SELECT error_message FROM run_audit WHERE run_id = 1')).scalar_one()
    assert reason == 'bad_schema'

    assert audit_statuses() == ['failed']

def test_same_file(tmp_path, monkeypatch):
    folder = tmp_path / 'incoming'
    folder.mkdir()
    monkeypatch.setenv('RAW_FOLDER', str(folder))
    write_csv(folder / 'sales_data_for_2025-01-01.csv', [create_row()])
    result = run_ingest(folder, '2025-01-01')
    assert result.returncode == 24, result.stderr
    with get_db() as conn:
        reason = conn.execute(text('SELECT error_message FROM run_audit WHERE run_id = 1')).scalar_one()
    assert reason == 'same_file'

    assert audit_statuses() == ['failed']

def test_unknown_store(incoming):
    write_csv(incoming / 'sales_data_for_2025-01-01.csv', [create_row(store_id='120')])
    result = run_ingest(incoming, '2025-01-01')
    assert result.returncode == 0, result.stderr
    with get_db() as conn:
        unknown_check = conn.execute(text("SELECT store_name FROM dim_store WHERE store_id = '120'")).scalar_one()
    assert unknown_check == 'Unknown'
    assert count('staging_table') == 1
    assert count('quarantine_table') == 0
    assert count('fact_table') == 1

    assert audit_statuses() == ['success']

def test_backfiller(incoming):
    write_csv(incoming / 'sales_data_for_2025-01-01.csv', [create_row(line_id='2'), create_row(order_id='ORD1002', line_id='3')])
    write_csv(incoming / 'sales_data_for_2025-01-02.csv', [create_row(line_id='3'), create_row(order_id='ORD1002', line_id='1')])
    write_csv(incoming / 'sales_data_for_2025-01-04.csv', [create_row(line_id='1', quantity='99999'), create_row(order_id='ORD1002', line_id='2'), create_row(order_id='ORD1003')])

    results = run_backfiller(incoming, '2025-01-01', '2025-01-04')
    assert results.returncode == 0, results.stderr
    assert '2025-01-03' in results.stderr
    assert count('staging_table') == 6
    assert count('quarantine_table') == 1
    assert count('fact_table') == 6

    assert audit_statuses() == ['success', 'success', 'success']

def test_metrics(incoming):
    view_names=['daily_completed_order_revenue',
                       'average_order_value',
                       'distinct_completed_orders',
                       'returns_per_day',
                       'revenue_per_store',
                       'top_products_by_sales',
    ]
    rows = [
        create_row(),
        create_row(line_id='2', product_id='35', quantity='2', discount_amount='0', status='returned', unit_price='20.22'),
        create_row(order_id='ORD1001', customer_id='20', product_id='23', store_id='10', quantity='2', discount_amount='0.1', unit_price='10.99'),
        create_row(order_id='ORD1002', customer_id='5', product_id='1', store_id='9', quantity='5', unit_price='99.99', discount_amount='0.1'),
        create_row(order_id='ORD1005', customer_id='99', product_id='9', store_id='30', quantity='15', unit_price='5.49', discount_amount='0.1')
    ]
    write_csv(incoming / 'sales_data_for_2025-01-01.csv', rows)
    result = run_ingest(incoming, '2025-01-01')
    assert result.returncode == 0, result.stderr
    before = snapshot(view_names)

    view = view_rows('daily_completed_order_revenue')
    assert view == [(date(year=2025,month=1,day=1), 4, Decimal('1256.08'))]

    view = view_rows('average_order_value')
    assert view == [(Decimal('314.02'),)]

    view = view_rows('distinct_completed_orders')
    assert view == [(4,)]

    view = view_rows('returns_per_day')
    assert view == [(date(year=2025,month=1,day=1), Decimal('40.44'), 1)]

    view = view_rows('revenue_per_store')
    assert view == [('40', 'Test store 40', Decimal('712.22')),
                    ('9', 'Unknown', Decimal('449.96')),
                    ('30', 'Unknown', Decimal('74.12')),
                    ('10', 'Unknown', Decimal('19.78'))]

    view = view_rows('top_products_by_sales')
    assert view == [('25', Decimal('712.22'), 1),
                    ('1', Decimal('449.96'), 1),
                    ('9', Decimal('74.12'), 1),
                    ('23', Decimal('19.78'), 1)]
    assert count('staging_table') == 5
    assert count('quarantine_table') == 0
    assert count('fact_table') == 5

    result = run_ingest(incoming, '2025-01-01')
    assert result.returncode == 20, result.stderr
    after = snapshot(view_names)
    assert before == after
    assert count('staging_table') == 5
    assert count('quarantine_table') == 0
    assert count('fact_table') == 5

    assert audit_statuses() == ['success', 'skipped']

def test_average_value_with_empty_db():
    view = view_rows('average_order_value')
    assert view == [(None,)]


def test_header_only(incoming):
    write_csv(incoming / 'sales_data_for_2025-01-01.csv', [])
    result = run_ingest(incoming, '2025-01-01')
    assert result.returncode == 0, result.stderr

    view = view_rows('average_order_value')
    assert view == [(None,)]
    assert count('staging_table') == 0

    assert audit_statuses() == ['success']

#order -> staging -> quarantine -> dims -> fact table -> 

def test_rollback_during_ingestion(incoming):
    try:
        with get_db() as conn:
            conn.execute(text('ALTER TABLE fact_table ADD CONSTRAINT boom CHECK (quantity <> 7)'))
            conn.commit()
        write_csv(incoming / 'sales_data_for_2025-01-01.csv', [create_row()])
        result = run_ingest(incoming, '2025-01-01')
        assert result.returncode == 26, result.stderr
        assert count('staging_table') == 0
        assert count('dim_customer') == 0
        assert count('dim_product') == 0

        assert audit_statuses() == ['failed']
    finally:
        with get_db() as conn:
            conn.execute(text('ALTER TABLE fact_table DROP CONSTRAINT boom'))
            conn.commit()