import pandas as pd
from collections import defaultdict
from datetime import datetime
from decimal import Decimal
import decimal
from typing import cast

error_dict = {
        'order_id' : ('missing_order_id', 'bad_order_id'),
        'line_id' : ('missing_line_id', 'bad_line_id'),
        'customer_id': ('missing_customer_id', 'bad_customer_id'),
        'product_id' : ('missing_product_id', 'bad_product_id'),
        'store_id': ('missing_store_id', 'bad_store_id'),
        'ordered_at':('missing_ordered_at', 'bad_ordered_at'),
        'quantity':('missing_qty', 'bad_qty'),
        'unit_price':('missing_unit_price', 'bad_unit_price'),
        'discount_amount':('missing_discount_amount', 'bad_discount_amount'),
        'status':('missing_status', 'bad_status')
    }
valid_discounts = [Decimal('0'), Decimal('0.05'), Decimal('0.2'), Decimal('0.1')]
max_unit_price = Decimal(202)

def validator(row: pd.Series): 
    errors = []
    order_id = row['order_id']
    if pd.isna(order_id):
        errors.append(error_dict['order_id'][0])
    elif not isinstance(order_id, str) or len(order_id) <= 3 or order_id[:3] != 'ORD':
        errors.append(error_dict['order_id'][1])

    line_id = row['line_id']
    if pd.isna(line_id):
        errors.append(error_dict['line_id'][0])
    else:
        try:
            line_id = int(line_id)
            if line_id not in range(1, 6):
                raise ValueError
        except ValueError:
            errors.append(error_dict['line_id'][1])

    customer_id = row['customer_id']
    if pd.isna(customer_id):
        errors.append(error_dict['customer_id'][0])
    elif not customer_id.isdecimal():
        errors.append(error_dict['customer_id'][1])

    product_id = row['product_id']
    if pd.isna(product_id):
        errors.append(error_dict['product_id'][0])
    elif not product_id.isdecimal():
        errors.append(error_dict['product_id'][1])

    store_id = row['store_id']
    if pd.isna(store_id):
        errors.append(error_dict['store_id'][0])
    elif not store_id.isdecimal():
        errors.append(error_dict['store_id'][1])  

    ordered_at = row['ordered_at']
    if pd.isna(ordered_at):
        errors.append(error_dict['ordered_at'][0])
    else:
        try:
            date = datetime.fromisoformat(ordered_at)
            if date.tzinfo is not None:
                raise ValueError
        except ValueError:
            errors.append(error_dict['ordered_at'][1])

    quantity = row['quantity']
    if pd.isna(quantity):
        errors.append(error_dict['quantity'][0])
    else:
        try: 
            qty = Decimal(quantity)
            if not (qty == qty.to_integral_value()) or qty <= 0 or qty > 100:
                raise ValueError
        except (decimal.InvalidOperation, ValueError):
            errors.append(error_dict['quantity'][1])

    unit_price = row['unit_price']
    if pd.isna(unit_price):
        errors.append(error_dict['unit_price'][0])
    else:
        try:
            price = Decimal(unit_price)
            if price.is_infinite() or price <= Decimal(0) or price != price.quantize(Decimal('0.01')) or price > max_unit_price:
                raise decimal.InvalidOperation
        except decimal.InvalidOperation:
            errors.append(error_dict['unit_price'][1])
        
    discount_amount = row['discount_amount']
    if pd.isna(discount_amount):
        errors.append(error_dict['discount_amount'][0])
    else:
        try:
            discount = Decimal(discount_amount)
            if discount not in valid_discounts:
                raise decimal.InvalidOperation
        except decimal.InvalidOperation:
            errors.append(error_dict['discount_amount'][1])

    status = row['status']
    if pd.isna(status):
        errors.append(error_dict['status'][0])
    elif status.lower() not in ['completed', 'cancelled', 'returned']:
        errors.append(error_dict['status'][1])

    return errors

def file_opener(path, run_id) -> tuple | None: 
    staging_set = dict() # (order_id, line_id) -> (line_number, row)
    quarantine_set = defaultdict(list) #(run_id, line_number as idx)
    
    conflicting_keys = set()
    equal_dupes = defaultdict(list)

    expected_columns = error_dict
    count = sum(1 for file in pd.read_csv(path, nrows=0) if file in expected_columns)
    if count != len(expected_columns):
        return None

    with pd.read_csv(path, chunksize=100, dtype=str) as reader:
        for chunk in reader:
            
            for idx, row in chunk.iterrows():
                errors_found = validator(row)
                idx = cast(int, idx) + 2
                if errors_found:
                    for reason in errors_found:
                        quarantine_set[(run_id, idx)].append((reason, row)) 
                else:
                    #handles cases for 01 / ' 1' for example
                    row['line_id'] = str(int(row['line_id'])) 
                    key = (row['order_id'], row['line_id'])
                    if key in conflicting_keys:
                        quarantine_set[(run_id, idx)].append(('conflicting_dupe', row))
                    elif key not in staging_set:
                        staging_set[key] = (idx, row)
                    else:
                        first_line, first_row = staging_set[key]
                        if first_row.equals(row):
                            equal_dupes[key].append((idx, row))
                        else:
                            if key in equal_dupes:
                                while equal_dupes[key]:
                                    dupe_idx, duped_row = equal_dupes[key].pop()
                                    quarantine_set[(run_id, dupe_idx)].append(('conflicting_dupe', duped_row))
                            staging_set.pop(key)
                            conflicting_keys.add(key)
                            quarantine_set[(run_id, idx)].append(('conflicting_dupe', row))
                            quarantine_set[(run_id, first_line)].append(('conflicting_dupe', first_row))
    return staging_set, quarantine_set, sum(len(val) for val in equal_dupes.values())



