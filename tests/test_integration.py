from pathlib import Path
from sqlalchemy import text
from connector import get_db
from helpers import create_row, write_csv, COLUMNS
import subprocess
import sys
import pytest
import csv

ROOT = Path(__file__).parent.parent
STORES = [{'store_id': '40', 'store_name': 'Test store 40'}, 
          {'store_id': '50', 'store_name': 'Test store 50'}, 
          {'store_id': '60', 'store_name': 'Test store 60'},
          {'store_id': '70', 'store_name': 'Test store 70'},
          {'store_id': '80', 'store_name': 'Test store 80'}
]  

@pytest.fixture(scope='session', autouse=True)
def schema():
    subprocess.run([sys.executable, 'migration.py'], cwd=ROOT, check=True)


@pytest.fixture(autouse=True)
def clean_db():
    with get_db() as conn:
        conn.execute(text('TRUNCATE dim_customer, dim_date, dim_product, dim_store, fact_table, '
                          'quarantine_table, run_audit, staging_table RESTART IDENTITY CASCADE'))
        conn.execute(text('INSERT INTO dim_store (store_id, store_name) '
                          'VALUES (:store_id, :store_name)'), STORES)
        conn.commit()

@pytest.fixture
def incoming(tmp_path, monkeypatch):
    folder = tmp_path / 'incoming'
    raw = tmp_path / 'raw'
    folder.mkdir()
    raw.mkdir()
    monkeypatch.setenv('RAW_FOLDER', str(raw))
    return folder

def run_ingest(source_file, date):
    result = subprocess.run([sys.executable, 'ingest.py', '-f', source_file, '-d', date], 
                            cwd=ROOT, capture_output=True, text=True)
    return result

def run_backfiller(source_folder, st_date, ed_date):
    result = subprocess.run([sys.executable, 'backfiller.py', '-f', source_folder, '-sd', st_date, '-ed', ed_date],
                            cwd=ROOT, capture_output=True, text=True)
    return result

def count(table):
    with get_db() as conn:
        return conn.execute(text(f'SELECT COUNT(*) FROM {table}')).scalar_one()

def audit_statuses():
    with get_db() as conn:
        return conn.execute(text('SELECT status FROM run_audit ORDER BY run_id')).scalars().all()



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

