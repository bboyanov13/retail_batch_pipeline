import numpy as np
import pandas as pd
from decimal import Decimal


np.random.seed(42)

store = {
    'store_id': ['25', '35', '40', '22', '12', '5', '3'],
    'name' : ['AmazonNY', 'AmazonIA', 'AmazonNE', 'AmazonUK', 'AmazonCA', 'AmazonNB', 'AmazonCY']
}

products = {
    'product_id' : ['25', '492', '9523', '4231', '55999', '69', '67', '99', '1'],
    'unit_price' : [Decimal(str(np.random.randint(low=5, high=200) + np.random.choice([0.5, 0.2, 0.99, 0.10, 0.05]))).quantize(Decimal('0.01')) for _ in range(9)]
}

customers = {
    'customer_id' : [i for i in range(21)],
    'name': [np.random.choice(['Michael', 'Jimmy', 'Gorgoyle', 'Dimitrina', 'Vladi']) + ' ' + np.random.choice(['Vladimirovich', 'Mayers', 'Jordan', 'Camille', 'Markov']) for _ in range(21)]
}
df_store = pd.DataFrame(store)
df_products = pd.DataFrame(products)
df_customers = pd.DataFrame(customers)


rows = 9999
n_orders = (rows // 3) 
order_ids = [f'ORD{1000+i}' for i in range(n_orders)]

data = {
    'order_id': np.repeat(order_ids, 3),
    'line_id': np.tile([1,2,3], n_orders),
    'customer_id': np.repeat(np.random.choice(customers['customer_id'], n_orders), 3),
    'product_id': np.random.choice(products['product_id'], rows),
    'store_id': np.repeat(np.random.choice(store['store_id'], n_orders), 3),
    'ordered_at': np.repeat(pd.date_range(start='2025-01-01', end='2025-02-01', periods=n_orders), 3),
    'quantity': np.random.randint(low=1, high=25, size=rows),
    'discount_amount': np.random.choice([0, 0.05, 0.2, 0.1], rows),
    'status': np.repeat(np.random.choice(['Completed', 'Cancelled', 'Returned'], n_orders), 3)
}

df = pd.DataFrame(data)

price_by_product = dict(zip(products['product_id'], products['unit_price']))
df['unit_price'] = df['product_id'].map(price_by_product)

step0 = len(df)
def add_issues(n):
    global df
    positions = np.random.choice(len(df), size=n, replace=False)
    for pos in positions:
        row = df.iloc[pos].copy()
        df = pd.concat([df, row.to_frame().T], ignore_index=True)

    positions = np.random.choice(len(df), size=n, replace=False)
    for pos in positions:
        df.loc[df.index[pos], 'order_id'] = ''

    positions = np.random.choice(len(df), size=n, replace=False)
    for pos in positions:
        df.loc[df.index[pos], 'quantity'] = np.random.choice([999999, -203, 0, 123456, -9999])
        
add_issues(500)
df.to_csv('data/datasets/dataset_malformed.csv', index=False)







'''
Here i was thinking that its better to go through file by file, since i think we need to have random number of daily orders
coming in everyday right. At a max of 10k
'''