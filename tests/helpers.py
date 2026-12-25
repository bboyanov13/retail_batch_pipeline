import csv
import sys
import subprocess
from conftest import ROOT
from connector import get_db
from sqlalchemy import text

COLUMNS = ['order_id', 'line_id', 'customer_id', 'product_id', 'store_id',
           'ordered_at', 'discount_amount', 'status', 'unit_price', 'quantity']

def create_row(**changes):
    row = {'order_id': 'ORD1000', 
           'line_id': '1', 
           'customer_id': '17',
           'product_id': '25', 
           'store_id': '40', 
           'ordered_at': '2025-01-01 00:00:00',
           'quantity': '7', 
           'discount_amount': '0.05', 
           'status': 'completed',
           'unit_price': '107.1'}
    row.update(changes)
    return row

def write_csv(path, rows):
    with path.open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)

def run_ingest(source_folder, date):
    result = subprocess.run([sys.executable, 'ingest.py', '-f', source_folder, '-d', date], 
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

def view_rows(view):
    with get_db() as conn:
        return conn.execute(text(f'SELECT * FROM {view}')).all()

def snapshot(view_names):
    view_dict=dict()
    for view in view_names:
        view_dict[view] = view_rows(view)
    return view_dict
