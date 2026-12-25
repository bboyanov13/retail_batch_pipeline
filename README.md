1. TIMESTAMPS are interpreted as UTC, and additions such as '+02:00' are regarded as wrong
2. Corrections are replacing old rows
3. Customer names are not stored
4. Unknown dimension members are created with 'Unknown' and are regarded as unknown entities
5. Rejected rows are rows with at least one issue(conflicting dupes included), duplicate_counts is the identical duplicates explicitly
6. Rejection rate tolerance is at 50%
7. Raw_files that were ingested stay as immutable, changed ones get added with <file_name>_run<run_id>
8. Identical files are skipped via checksum comparison, identical rows inside a file are counted but not stored again, and if a key conflicts, then the rows with that key are quarantined, regardless of order
9. Missing or malformed ids are quarantined
10. Rows left out after an correction(first file 100 rows, second 98) are not deleted
11. run_id in the fact table refers to the last run_id that actually changed that row
12. Valid discount rates are: [0, 0.05. 0.1, 0.2]
13. A missing date in the range given to the backfiller, is only raised as a warning, and does not change the exit code
14. Duplicates are accounted as rejections, but are not considered when checking for the rejection rate tolerance threshold 



Run in this order:
1. migration.py
2. seed.py
3. ingest.py (here we run warehouse) + -f + -d
    - Here, we type in 'uv run ingest.py' + -f for the folder name, eg. source_files, and then -d for date, eg. 2025-01-01
        eg. uv run ingest.py -f source_files -d 2025-01-01


Error codes:
Backfiller code 10+:
11 - Folder not Found
12 - Folder found, but no files whatsoever
13 - Failure encountered, while backfilling. Check the failed dates in log
14 - Starting date should be less or equal to ending date

Ingest code 20+:
0 - Ingestion complete!
20 - File has been ingested, and nothing was changed!
21 - File exists but we don't have permission to edit!
22 - File does not exists, yet we don't have permission to edit!
23 - File not found!
24 - SameFile?
25 - Bad schema!
26 - Exception during the loading of:
    - Staging_set!
    - Quarantined_set!
    - Dimensions(dim_store / product / customer / date)!
    - Fact table!
27 - Rejection rate > 50%!
29 - Ingestion Failed! Please check logs!