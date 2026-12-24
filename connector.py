from sqlalchemy import create_engine
from environment_variables import Config
from contextlib import contextmanager

config = Config()
engine = create_engine(config.db_conn())

@contextmanager
def get_db():
    with engine.connect() as conn:
        yield conn   