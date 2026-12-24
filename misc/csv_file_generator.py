import pandas as pd
from datetime import datetime, timedelta
from collections import defaultdict
#read file / get min+max
dataset = pd.read_csv('data/datasets/dataset_malformed.csv')
min_date = dataset['ordered_at'].min()
max_date = dataset['ordered_at'].max()

#get the buckets of dates
dates = defaultdict(list)
current_date = min_date
while current_date < max_date:
    dates[current_date[:10]] = []
    current_date = datetime.isoformat(datetime.fromisoformat(current_date) + timedelta(days=1))


for i in range(0, len(dataset)):
    get_date = dataset.iloc[i]['ordered_at']
    get_date = datetime.isoformat(datetime.fromisoformat(get_date))
    dates[get_date[:10]].append(i)


for date, positions in dates.items():
    new_df = pd.DataFrame()
    for pos in positions:
        actual_row = dataset.iloc[pos]
        new_df = pd.concat([new_df, actual_row.to_frame().T])
    new_df.to_csv(f'data/source_files/sales_data_for_{date}.csv', index=False)
    
