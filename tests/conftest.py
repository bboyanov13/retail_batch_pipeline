import os 
os.environ['POSTGRES_DB'] = 'retail_test'
import pytest
import sys
import subprocess
from pathlib import Path
from connector import get_db, engine
from sqlalchemy import text

ROOT = Path(__file__).parent.parent
STORES = [{'store_id': '40', 'store_name': 'Test store 40'}, 
          {'store_id': '50', 'store_name': 'Test store 50'}, 
          {'store_id': '60', 'store_name': 'Test store 60'},
          {'store_id': '70', 'store_name': 'Test store 70'},
          {'store_id': '80', 'store_name': 'Test store 80'}
]  
@pytest.fixture(scope='session', autouse=True)
def only_test_db():
    assert engine.url.database == 'retail_test'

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

