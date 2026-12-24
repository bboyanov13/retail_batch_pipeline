import connector
import pathlib
from sqlalchemy import text


def create_tables():
    with connector.get_db() as conn:
        sql_files = pathlib.Path('SQLFiles/')
        for file in sorted(sql_files.glob('*.sql')):
            conn.execute(text(file.read_text()))
        conn.commit()

if __name__ == '__main__':
    create_tables()
    