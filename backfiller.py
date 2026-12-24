import pathlib
import subprocess
import sys
import logging
import argparse
from datetime import datetime, timedelta

logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')
logger = logging.getLogger(__name__)

PATH = pathlib.Path('source_files')


def inputs() -> tuple[str, datetime, datetime]: 
    def valid_date(value):
        return datetime.strptime(value, '%Y-%m-%d')
    parser = argparse.ArgumentParser()
    parser.add_argument('-f', '--folder', type=str, default=PATH, help='The target folder we want to search for the file')
    parser.add_argument('-sd', '--starting_date', type=valid_date, required=True, help='The starting date for the file we are searching for')
    parser.add_argument('-ed', '--ending_date', type=valid_date, required=True, help='The ending date for the file we are searching for')
    args = parser.parse_args()
    return args.folder, args.starting_date, args.ending_date


def path_finder():
    contents = []
    user_path, st_date, end_date = inputs() 
    if st_date > end_date:
        logger.error('The starting date should be less or equal to ending date!')
        sys.exit(14)
    user_path = pathlib.Path(user_path)
    temp_path = 'data' / user_path
    if not temp_path.exists():
        logger.error('folder %s not found!', temp_path.name)
        sys.exit(11)
    day = st_date
    while day <= end_date:
        date = datetime.strftime(day, '%Y-%m-%d')
        target_file = temp_path / f'sales_data_for_{date}.csv'
        if not target_file.is_file():
            logger.warning('A file for date %s is missing!', date)
        else:
            contents.append(target_file)
        day += timedelta(days=1)
    if not contents:
        logger.error('no files found!')
        sys.exit(12)
    return contents, user_path
    
def backfill(contents, path):
    failures = []

    for file in contents:
        date = file.stem[-10:]
        result = subprocess.run([sys.executable, 'ingest.py', '-f', path, '-d', date])  
        if result.returncode != 0:
            if result.returncode == 20:
                logger.info('the file for date %s has been ingested already', date)
            else:
                logger.warning('the backfill for date %s did not finish properly! Reason %s', date, result.returncode)
                failures.append(date)
        else:
            logger.info('the backfill for date %s finished successfully!', date)
    logger.info('Count of failures: %s, List with failures: %s', len(failures), failures)
    if failures:
        sys.exit(13)
        
if __name__ == '__main__':
    contents, path = path_finder()
    backfill(contents, path)
