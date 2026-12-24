import pandas as pd
from validate import validator, file_opener
from pathlib import Path
from ingest import calculate_md5_checksum, folder_logic
from helpers import create_row, write_csv
import pytest
from sqlalchemy import text
from connector import get_db


#Folder Logic Tests
def test_folder_logic_returns_path_when_file_found(tmp_path):
    path = tmp_path / 'sales_data_for_2025-01-01.csv'
    write_csv(path, [])
    assert folder_logic(tmp_path, '2025-01-01') == path

def test_folder_logic_returns_none_when_file_not_found(tmp_path):
    path = tmp_path / 'sales_data_for_2025-01-01.csv'
    write_csv(path, [])
    assert folder_logic(tmp_path, '2025-01-02') is None
    
def test_folder_logic_bad_file_names(tmp_path):
    bad_name = tmp_path / 'salesZ_data_for_2025-01-01.csv'
    not_sales = tmp_path / 'refunds_2025-01-01.csv'
    bad_word = tmp_path / 'sales_data_f@r_2025-01-01.csv'
    diff_date = tmp_path / 'sales_data_for_2025-01-02.csv'
    write_csv(bad_name, [])
    write_csv(not_sales, [])
    write_csv(bad_word, [])
    write_csv(diff_date, [])
    assert folder_logic(tmp_path, '2025-01-01') is None

#Checksum Tests
def test_checksum_same_content_same_result(tmp_path):
    path_x = tmp_path / 'x.csv'
    path_y = tmp_path / 'y.csv'
    write_csv(path_x, [create_row()])
    write_csv(path_y, [create_row()])
    assert calculate_md5_checksum(path_y) == calculate_md5_checksum(path_x)

def test_checksum_different_content_different_result(tmp_path):
    path_x = tmp_path / 'x.csv'
    path_y = tmp_path / 'y.csv'
    write_csv(path_x, [create_row()])
    write_csv(path_y, [create_row(line_id='2')])
    assert calculate_md5_checksum(path_y) != calculate_md5_checksum(path_x)

def test_checksum_validity(tmp_path):
    path_x = tmp_path / 'x.csv'
    write_csv(path_x, [create_row()])
    chk_sum, row_count = calculate_md5_checksum(path_x)
    assert chk_sum == chk_sum.upper()
    assert len(chk_sum) == 32

def test_row_count_validity(tmp_path):
    path_x = tmp_path / 'x.csv'
    write_csv(path_x, [create_row() for _ in range(10)])
    chk_sum, row_count = calculate_md5_checksum(path_x)
    assert row_count == 10

