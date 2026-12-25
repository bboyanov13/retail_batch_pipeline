import pathlib, hashlib, argparse, shutil, os, stat, sys
import connector
import logging
from datetime import datetime
from sqlalchemy import text
from validate import file_opener
from decimal import Decimal
from zoneinfo import ZoneInfo
from warehouse import load_dimensions, load_fact

#globals
RAW_FOLDER = pathlib.Path(os.getenv('RAW_FOLDER', 'data/raw_data'))

def inputs() -> tuple[str, str]: 
    def valid_date(value):
        return datetime.strptime(value, '%Y-%m-%d')
    parser = argparse.ArgumentParser()
    parser.add_argument('-f', '--folder', type=str, required=True, help='The target folder we want to search for the file')
    parser.add_argument('-d', '--date', type=valid_date, required=True, help='The date for the folder we are searching for', )
    args = parser.parse_args()
    return args.folder, datetime.strftime(args.date, '%Y-%m-%d')

def folder_logic(target_folder, target_file_date) -> pathlib.Path | None:
    file = f'sales_data_for_{target_file_date}.csv'
    path = target_folder / file
    if not path.is_file():
        return None
    return path

def calculate_md5_checksum(path) -> tuple[str, int]:
    with open(path, 'rb') as file:
        file = file.read()
        return hashlib.md5(file).hexdigest().upper(), len(file.splitlines()) - 1

if __name__ == '__main__':
    logger = logging.getLogger(__name__)
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')

    try:
        target_path, target_date = inputs()
        target_path = 'data' / pathlib.Path(target_path)
        if not target_path.exists():
            raise Exception(f'Folder {target_path.name} does not exist!')
        path = folder_logic(target_path, target_date)
        
        if not path:
            raise Exception(f'Date {target_date} does not exist!')
        checksum, row_counts = calculate_md5_checksum(path)

        query = text('''
            SELECT * 
            FROM run_audit 
            WHERE status = 'success' AND original_file = :file
            ORDER BY ingestion_timestamp DESC 
            LIMIT 1
        ''')
        #check if the file has been digested already
        with connector.get_db() as conn:
            result = conn.execute(query, {'file': str(pathlib.Path(path).name)})
            result = result.first()

        #file ingested + nothing changed since
        if result and result.checksum == checksum:
            query = text('''
                INSERT INTO run_audit (checksum, row_counts, original_file, status) 
                VALUES (:checksum, :row_counts, :original_file, :status)
                RETURNING run_id
            ''')

            params = {
                'checksum' : checksum,
                'row_counts': row_counts,
                'original_file': str(pathlib.Path(path).name),
                'status': 'skipped'
            }
        
            with connector.get_db() as conn:
                result = conn.execute(query, params)
                conn.commit()  
                sys.exit(20)

        #file was ingested and something perhaps changed 
        #this launched a new audit, and returns an run_id we will use in multiple places
        query = text('''
                INSERT INTO run_audit (checksum, row_counts, original_file) 
                VALUES (:checksum, :row_counts, :original_file)
                RETURNING run_id
            ''')
        
        params = {
            'checksum' : checksum,
            'row_counts': row_counts,
            'original_file': str(pathlib.Path(path).name)
            }
        
        with connector.get_db() as conn:
            qry_result = conn.execute(query, params)
            run_id = qry_result.scalar_one()
            conn.commit() 

        #since the file might have changed, we might need a new copy for our raw_files
        src = pathlib.Path(path)
        file_name = src.name

        #we append a run_id to the file's name(name + date + run_id + .csv)
        if result and result.checksum != checksum:
            file_name = f'{src.stem}_run{run_id}{src.suffix}'
        dest = RAW_FOLDER / file_name

        error_message = None
        code = None
        #here we are trying to copy the file from source -> raw_data and set it to immutable
        try:
            shutil.copy2(src, dest)
            os.chmod(dest, stat.S_IREAD)
        #We can't set a permission ->
        except PermissionError:
            #because it already exists
            if dest.exists():
                dest_file_checksum = calculate_md5_checksum(dest)[0]
                #and the checksums don't match -> investigate
                if checksum != dest_file_checksum:
                    error_message = 'change_detected'
                    logger.error(error_message)
                    code = 21
            #else it doesn't but we don't have permission
            else:
                error_message = 'permission_denied'
                logger.error(error_message)
                code = 22
        #file dissapeared
        except FileNotFoundError:
            error_message = 'file_not_found'
            logger.error(error_message)
            code = 23
        #same file error
        except shutil.SameFileError:
            error_message = 'same_file'
            logger.error(error_message)
            code = 24
        #At this point we have moved the file to raw_data,
        #and changed its permissions(since we dont have an error code)
        if not code:
            file = file_opener(path, run_id)
            #a column missing
            if not file:
                error_message = 'bad_schema'
                logger.error(error_message)
                code = 25
            #everything is there, so
            else:
                staging_set, quarantine_set, equal_dupes = file
                accepted_rows = len(staging_set)
                quarantined_rows = len(quarantine_set) 
                duplicate_counts = equal_dupes
                rejected_rows = quarantined_rows + duplicate_counts
                total_rows = accepted_rows + rejected_rows 
                #if the percentage of failed/quarantined rows > 50% of the overall rows the file had
                #the file fails altogether
                if quarantined_rows * 100 > total_rows * 50:
                    error_message = f'rejection_rate > 50%: ({quarantined_rows} of {total_rows} rows)'
                    logger.error(error_message)
                    code = 27
                if not code:
                    with connector.get_db() as conn:
                            try:
                                #if we have rows for our staging_set then we add them, 
                                #and specifically the changed items only
                                if staging_set:
                                    for key, value in staging_set.items():
                                        order_id, line_id = key
                                        line_number, row = value
                                        query = text(''' 
                                            INSERT INTO staging_table (order_id, line_id, customer_id, product_id, store_id, ordered_at, quantity, unit_price, discount_amount, run_id, status_order)
                                                VALUES (:order_id, :line_id, :customer_id, :product_id, :store_id, :ordered_at, :quantity, :unit_price, :discount_amount, :run_id, :status_order)
                                                ON CONFLICT (order_id, line_id) DO UPDATE SET
                                                customer_id     = EXCLUDED.customer_id,
                                                product_id      = EXCLUDED.product_id,
                                                store_id        = EXCLUDED.store_id,
                                                ordered_at      = EXCLUDED.ordered_at,
                                                quantity        = EXCLUDED.quantity,
                                                unit_price      = EXCLUDED.unit_price,
                                                discount_amount = EXCLUDED.discount_amount,
                                                run_id          = EXCLUDED.run_id,
                                                status_order    = EXCLUDED.status_order
                                                WHERE (staging_table.quantity, staging_table.unit_price, staging_table.customer_id, staging_table.product_id, staging_table.store_id, staging_table.ordered_at, staging_table.discount_amount, staging_table.status_order)
                                                    IS DISTINCT FROM (EXCLUDED.quantity, EXCLUDED.unit_price, EXCLUDED.customer_id, EXCLUDED.product_id, EXCLUDED.store_id, EXCLUDED.ordered_at, EXCLUDED.discount_amount, EXCLUDED.status_order);
                                        ''')
                                        params = {
                                            'order_id': row['order_id'], 'line_id': row['line_id'], 'customer_id': row['customer_id'],
                                            'product_id': row['product_id'], 'store_id': int(row['store_id']), 'ordered_at': datetime.fromisoformat(row['ordered_at']).replace(tzinfo=ZoneInfo('UTC')),
                                            'quantity': Decimal(str(row['quantity'])), 'unit_price': Decimal(str(row['unit_price'])), 'discount_amount': Decimal(str(row['discount_amount'])),
                                            'run_id': int(run_id), 'status_order': row['status'].lower() 
                                        }
                                        conn.execute(query, params)
                                #if we have quarantined rows, we add them as well
                                if quarantine_set:    
                                    for key, value in quarantine_set.items():
                                        _, line_number = key
                                        for reason, row in value:    
                                            query = text(''' 
                                                INSERT INTO quarantine_table (line_number, run_id, reason, contents)
                                                    VALUES (:line_number, :run_id, :reason, :contents);
                                            ''') 
                                            params = {
                                                'line_number': line_number,
                                                'run_id': run_id,
                                                'reason': reason,
                                                'contents': str(row)
                                            }
                                            conn.execute(query, params)

                                #here we set our dimensions based on the data we have,
                                #since we will run into errors if FKs dont point anywhere
                                #fact table gets computed as well from staging set
                                load_dimensions(conn)
                                load_fact(run_id, conn)
                                query = text('''
                                        UPDATE run_audit 
                                        SET accepted = :accepted,
                                            rejected = :rejected,
                                            duplicate_counts = :dupes
                                        WHERE run_id = :run_id
                                        ''')
                                params = {
                                    'run_id': run_id,
                                    'accepted':accepted_rows,
                                    'rejected':rejected_rows,
                                    'dupes':duplicate_counts
                                }
                                conn.execute(query, params)
                                conn.commit()
                            #if an exception rises 
                            except Exception as exc:
                                conn.rollback()
                                code = 26
                                error_message = f'{type(exc).__name__}: {exc}'
                                logger.exception(error_message)
        #if an error code rose anywhere, we are considering the run as failed
        #if not, we say that the run is successful
        with connector.get_db() as conn:
            status = 'success' if not code else 'failed'
            conn.execute(text('UPDATE run_audit SET status = :status, error_message = :error_message WHERE run_id = :run_id '), {'status':status, 'run_id':run_id, 'error_message': error_message})
            conn.commit()
            if code:
                sys.exit(code)
    #in case that anything broke the ingestion
    except Exception:
        logger.exception('ingest failed!')
        sys.exit(29)