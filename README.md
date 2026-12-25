## Rules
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



## Run order
1. migration.py
2. seed.py
3. ingest.py (here we run warehouse) + -f + -d
    - Here, we type in 'uv run ingest.py' + -f for the folder name, eg. source_files, and then -d for date, eg. 2025-01-01
        eg. uv run ingest.py -f source_files -d 2025-01-01


## Exit codes

### Backfiller (`backfiller.py`)

| Code | Meaning |
|------|---------|
| 0 | All days processed |
| 11 | Folder not found |
| 12 | Folder found, but no files in the date range |
| 13 | At least one day failed while backfilling. Check the failed dates in the log |
| 14 | Starting date must be earlier than or equal to the ending date |

A day with no file only logs a warning and does not change the exit code.

### Ingest (`ingest.py`)

| Code | Meaning |
|------|---------|
| 0 | Ingestion complete |
| 20 | File already ingested, nothing changed (counts as success) |
| 21 | File exists, but we don't have permission to edit it |
| 22 | File does not exist, and we don't have permission to edit it |
| 23 | File not found |
| 24 | Same file: the raw folder and the input folder are the same |
| 25 | Bad schema |
| 26 | Database load failed. The whole transaction was rolled back (staging, quarantine, dimensions and fact), so nothing is partially committed |
| 27 | Rejection rate above 50% (quarantined rows only, duplicates don't count) |
| 29 | Unexpected failure. Check the logs |

```mermaid
flowchart LR
    CRON[cron daily] --> ING[ingest.py]
    BF[backfiller.py date range] -->|one run per day| ING
    SRC[Source CSV] --> ING
    ING -->|checksum + copy| RAW[(Raw folder)]
    ING --> VAL[validate.py]
    ING <-->|checksum check, status, counts| AUD[(run_audit)]

    subgraph TX [One transaction: all or nothing]
        STG[(staging_table)]
        Q[(quarantine_table)]
        DIM["load_dimensions<br/>warehouse.py"]
        FACT["load_fact<br/>warehouse.py"]
        WH[(dim tables + fact_table)]
        STG --> DIM --> FACT --> WH
    end

    VAL -->|valid rows| STG
    VAL -->|invalid rows + reason| Q
    WH --> VIEWS[SQL views]
    VIEWS --> DASH["dashboard.py<br/>Streamlit"]
```