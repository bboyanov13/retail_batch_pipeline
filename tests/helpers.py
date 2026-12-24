import csv

COLUMNS = ['order_id', 'line_id', 'customer_id', 'product_id', 'store_id',
           'ordered_at', 'discount_amount', 'status', 'unit_price', 'quantity']

def create_row(**changes):
    row = {'order_id': 'ORD1000', 'line_id': '1', 'customer_id': '17',
           'product_id': '25', 'store_id': '40', 'ordered_at': '2025-01-01 00:00:00',
           'quantity': '7', 'discount_amount': '0.05', 'status': 'completed',
           'unit_price': '107.1'}
    row.update(changes)
    return row

def write_csv(path, rows):
    with path.open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)

