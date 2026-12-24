import pandas as pd
from helpers import COLUMNS, write_csv, create_row

def test_write_csv(tmp_path):
    path = tmp_path / 'x.csv'
    write_csv(path, [create_row(), create_row(line_id='2')])
    df = pd.read_csv(path, dtype=str)
    assert list(df.columns) == COLUMNS
    assert len(df) == 2
    