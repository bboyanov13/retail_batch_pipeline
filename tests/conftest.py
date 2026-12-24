import os 
os.environ['POSTGRES_DB'] = 'retail_test'

import pytest
from connector import engine

@pytest.fixture(scope='session', autouse=True)
def only_test_db():
    assert engine.url.database == 'retail_test'