import os
from pathlib import Path
from dotenv import load_dotenv
from urllib.parse import quote_plus
load_dotenv(Path(__file__).parent / '.env')

class Config:
    def __init__(self):
        password = quote_plus(os.environ['POSTGRES_PASSWORD'])
        db_name = os.getenv('POSTGRES_DB', 'postgres')
        host = os.getenv('POSTGRES_HOST', 'localhost')
        self._db_conn = f'postgresql+psycopg://postgres:{password}@{host}:5432/{db_name}'

    def db_conn(self):
        return self._db_conn  







    

