import pandas as pd
from sqlalchemy import text
import pathlib
import connector
from typing import cast

TARGET = 'stores.csv'

def root_folder() -> dict: #returns a dict
    contents = dict()
    root_folder = pathlib.Path('data/datasets')
    for file in root_folder.iterdir():
        contents[file.name] = file
    return contents

def load_stores():
    contents = root_folder()
    if TARGET not in contents:
        return 'stores_data_not_found'

    with pd.read_csv(contents[TARGET], chunksize=100, dtype=str) as file:
        # if file.empty:
        #     return 'no_rows'
        with connector.get_db() as conn:

            for chunk in file:
                for _, row in chunk.iterrows():
                    query = text('''
                        INSERT INTO dim_store (store_id, store_name)
                            VALUES (:store_id, :store_name)
                        ON CONFLICT (store_id) DO UPDATE SET store_name = EXCLUDED.store_name
                    ''')
                    params = {
                        'store_id': row['store_id'],
                        'store_name': row['name']
                    }
                    conn.execute(query, params)
            conn.commit()

if __name__ == '__main__':
    load_stores()
