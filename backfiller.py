import pathlib, subprocess, sys, logging

logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')
logger = logging.getLogger(__name__)

path = pathlib.Path('data/source_files')

def path_finder():
    contents = []
    if not path.exists():
        logger.error('folder %s not found!', path.name)
        sys.exit(11)
    for file in sorted(path.iterdir()):
        if file.suffix == '.csv':
            contents.append(file)
    if not contents:
        logger.error('no files found!')
        sys.exit(12)
    return contents
    
def backfill(contents):
    failures = []
    for file in contents:
        date = file.stem[-10:]
        result = subprocess.run([sys.executable, 'ingest.py', '-f', 'source_files', '-d', date])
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
    contents = path_finder()
    backfill(contents)
