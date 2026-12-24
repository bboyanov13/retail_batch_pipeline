import pandas as pd
from validate import validator, file_opener
import pytest


def make_row(**changes):
    row = {
        'order_id': 'ORD1000',
        'line_id': '1',
        'customer_id': '23',
        'product_id': '25',
        'store_id': '25',
        'ordered_at': '2025-01-05',
        'quantity': '13',
        'discount_amount': '0.2',
        'unit_price': '5.00',
        'status': 'completed'
    }
    row.update(changes)
    return pd.Series(row)

@pytest.mark.parametrize('field, value, reason', [
    ('quantity', '0', 'bad_qty'),
    ('quantity', '-25', 'bad_qty'),
    ('quantity', '9999', 'bad_qty'),
    ('quantity', None, 'missing_qty'),
    ('status', None, 'missing_status'),
    ('status', 'goglr', 'bad_status'),
    ('discount_amount', '-0.2534251234', 'bad_discount_amount'),
    ('order_id', '123', 'bad_order_id'),
    ('line_id', '99', 'bad_line_id'),
    ('customer_id', 'a1 sucks', 'bad_customer_id'),
    ('line_id', 'x', 'bad_line_id'),
    ('line_id', None, 'missing_line_id'),
    ('ordered_at', '2025-01-01T10:00:00+02:00', 'bad_ordered_at'),
    ('discount_amount', '1.0', 'bad_discount_amount'),
    ('unit_price', '5.99999999', 'bad_unit_price'),
    ('unit_price', 'Infinity', 'bad_unit_price'),
    ('unit_price', None, 'missing_unit_price'),
    ('unit_price', '1E+30', 'bad_unit_price'),
    ('unit_price', '0', 'bad_unit_price'),
    ('unit_price', '203.1', 'bad_unit_price')
])


def test_bad_values(field, value, reason):
    result = validator(make_row(**{field:value}))
    assert result == [reason]

def test_clean_file(tmp_path):
    csv = tmp_path / 'sales.csv'
    csv.write_text(
    'order_id,line_id,customer_id,product_id,store_id,ordered_at,quantity,discount_amount,status,unit_price\n'
    'ORD1000,1,17,25,40,2025-01-01 00:00:00,7,0.05,Cancelled,107.1\n'
    )
    file = file_opener(path=csv, run_id=1)
    assert file is not None
    staging, quarantine, dupes = file
    assert len(staging) == 1
    assert not quarantine
    assert dupes == 0

def test_missing_column(tmp_path):
    csv = tmp_path / 'sales.csv'
    csv.write_text(
    'order_id,line_id,customer_id,product_id,store_id,ordered_at,quantity,discount_amount,status\n'
    'ORD1000,1,17,25,40,2025-01-01 00:00:00,7,0.05,Cancelled\n'
    )
    assert file_opener(path=csv, run_id=1) is None

def test_empty_cellthe(tmp_path):
    csv = tmp_path / 'sales.csv'
    csv.write_text(
    'order_id,line_id,customer_id,product_id,store_id,ordered_at,quantity,discount_amount,status,unit_price\n'
    'ORD1000,1,17,25,40,2025-01-01 00:00:00,7,0.05,Cancelled,\n'
    )
    file = file_opener(path=csv, run_id=1)
    assert file is not None
    staging, quarantine, dupes = file
    assert len(staging) == 0
    assert quarantine[1, 2][0][0] == 'missing_unit_price'
    assert dupes == 0

def test_same_duplicates(tmp_path):
    csv = tmp_path / 'sales.csv'
    csv.write_text(
    'order_id,line_id,customer_id,product_id,store_id,ordered_at,quantity,discount_amount,status,unit_price\n'
    'ORD1000,1,17,25,40,2025-01-01 00:00:00,7,0.05,Cancelled,107.1\n'
    'ORD1000,1,17,25,40,2025-01-01 00:00:00,7,0.05,Cancelled,107.1\n'
    )
    file = file_opener(path=csv, run_id=1)
    assert file is not None
    staging, quarantine, dupes = file
    assert len(staging) == 1
    assert dupes == 1
    assert quarantine == {}

def test_conflicting_duplicates(tmp_path):
    csv = tmp_path / 'sales.csv'
    csv.write_text(
    'order_id,line_id,customer_id,product_id,store_id,ordered_at,quantity,discount_amount,status,unit_price\n'
    'ORD1000,1,17,25,40,2025-01-01 00:00:00,7,0.05,Cancelled,107.1\n'
    'ORD1000,1,18,25,40,2025-01-01 00:00:00,7,0.05,Cancelled,107.1\n'
    )
    file = file_opener(path=csv, run_id=1)
    assert file is not None
    staging, quarantine, dupes = file
    assert staging == {}
    assert dupes == 0
    assert quarantine.keys() == {(1, 2), (1, 3)}
    assert quarantine[(1,2)][0][0] == 'conflicting_dupe'

def test_conflicting_duplicates_after_complete_duplicates(tmp_path):
    csv = tmp_path / 'sales.csv'
    csv.write_text(
    'order_id,line_id,customer_id,product_id,store_id,ordered_at,quantity,discount_amount,status,unit_price\n'
    'ORD1000,1,17,25,40,2025-01-01 00:00:00,7,0.05,Cancelled,107.1\n'
    'ORD1000,1,17,25,40,2025-01-01 00:00:00,7,0.05,Cancelled,107.1\n'
    'ORD1000,1,17,25,40,2025-01-01 00:00:00,7,0.10,Cancelled,107.1\n'
    )
    file = file_opener(path=csv, run_id=1)
    assert file is not None
    staging, quarantine, dupes = file
    assert staging == {}
    assert dupes == 0
    assert quarantine.keys() == {(1, 2), (1, 3), (1, 4)}

def test_conflicting_duplicates_before_complete_duplicates(tmp_path):
    csv = tmp_path / 'sales.csv'
    csv.write_text(
    'order_id,line_id,customer_id,product_id,store_id,ordered_at,quantity,discount_amount,status,unit_price\n'
    'ORD1000,1,17,25,40,2025-01-01 00:00:00,7,0.05,Cancelled,107.1\n'
    'ORD1000,1,17,25,40,2025-01-01 00:00:00,7,0.10,Cancelled,107.1\n'
    'ORD1000,1,17,25,40,2025-01-01 00:00:00,7,0.05,Cancelled,107.1\n'
    )
    file = file_opener(path=csv, run_id=1)
    assert file is not None
    staging, quarantine, dupes = file
    assert staging == {}
    assert dupes == 0
    assert quarantine.keys() == {(1, 2), (1, 3), (1, 4)}

def test_idx_correct_numbering(tmp_path):
    csv = tmp_path / 'conflicts.csv'
    header = 'order_id,line_id,customer_id,product_id,store_id,ordered_at,quantity,discount_amount,status,unit_price\n'
    lines = [header]
    for i in range(1, 151):                  # i = 1..150, the data row number
        price = '' if i == 150 else '107.1'  # empty only on row 150
        lines.append(f'ORD{1000 + i},1,17,25,40,2025-01-01 00:00:00,7,0.05,Cancelled,{price}\n')
    csv.write_text(''.join(lines))
    file = file_opener(path=csv, run_id=1)
    assert file is not None
    staging, quarantine, dupes = file
    assert len(staging) == 149
    assert dupes == 0
    assert quarantine[(1, 151)][0][0] == 'missing_unit_price'

