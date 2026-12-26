# Retail Sales Data Warehouse

A batch pipeline for a retailer's daily sales exports. Daily CSV files are copied to an immutable raw folder, validated with Python, loaded into PostgreSQL (staging, then a dimensional warehouse), exposed through SQL reporting views and shown on a Streamlit dashboard.

![Dashboard](docs/dashboard.png)

## Architecture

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

**Fact grain:** one row in `fact_table` per order line, identified by `(order_id, line_id)`.

## Prerequisites

- Docker (running)
- Python
- [uv](https://docs.astral.sh/uv/)

## Setup

Run these in a terminal:

```bash
git clone https://github.com/bboyanov13/retail_batch_pipeline.git
cd retail_batch_pipeline
uv sync
cp .env.example .env
```

Open `.env` and set a password: `POSTGRES_PASSWORD=<your password>`. This is the only required value, and `.env` is never committed.

Start PostgreSQL, Adminer and the dashboard (Docker must be running):

```bash
docker compose up -d --build
```

Optional environment variables (they have defaults and do not belong in `.env` unless you want to change them):

| Variable | Default | Meaning |
|----------|---------|---------|
| `POSTGRES_DB` | `postgres` | Database name |
| `POSTGRES_HOST` | `localhost` | Database host (`db` inside Docker Compose) |
| `RAW_FOLDER` | `data/raw_data` | Where original files are preserved |

## Create the schema and reference data

Run from the project root, in this order:

```bash
uv run migration.py   # creates all tables and the reporting views
uv run seed.py        # loads the stores reference data (dim_store)
```

## Generate sample data

Skip this if you have your own daily files in `data/source_files/`.

```bash
uv run misc/dataset_generator.py   # creates the full synthetic dataset (kept as a backup)
uv run misc/csv_file_generator.py  # splits it into daily CSV files in data/source_files/
```

Files are named `sales_data_for_YYYY-MM-DD.csv`.

## Ingest

Ingest one day. `-f` is the folder name under `data/` (or an absolute path) and `-d` is the processing date:

```bash
uv run ingest.py -f source_files -d 2025-01-01
```

With the generated data, after ingesting `2025-01-01` you should see:

- `run_audit`: status `success`, 342 rows in the file, 291 accepted, 51 rejected (of which 14 are identical duplicates), no error
- 291 rows in `staging_table` and 291 in `fact_table`
- 37 rows in `quarantine_table` (quarantined + duplicates = rejected)
- average order value of 2722.41 in view average_order_value

### Backfill a date range

```bash
uv run backfiller.py -f source_files -sd 2025-01-02 -ed 2025-01-05
```

This ingests every file from 2025-01-02 to 2025-01-05 (`-f` defaults to `source_files`). With the generated data all days succeed. A day with no file is logged as a warning and skipped. A day that fails is logged, the remaining days are still processed, and the command exits with code 13 at the end.

### Daily schedule

Create the log folder once (`mkdir -p logs`), then add this line with `crontab -e`. It ingests yesterday's file every day at 12:00 (macOS syntax; on Linux use `date -d yesterday +\%F`):

```
0 12 * * * cd /path/to/retail_batch_pipeline && .venv/bin/python ingest.py -f source_files -d $(date -v-1d +\%F) >> logs/cron.log 2>&1
```

## Dashboard

The dashboard starts with `docker compose up` and reads the SQL views, so it shows whatever you have ingested so far. Open <http://localhost:8501>.

It shows daily revenue, order volume, top products, store performance and summary numbers (average order value, distinct completed orders, total returned orders).

## Tests

The tests run against a separate database called `retail_test`, never against your real data. Create it once:

```bash
docker compose exec db psql -U postgres -c "CREATE DATABASE retail_test;"
```

Then:

```bash
uv run pytest -v
```

You can run the tests before or after ingesting data. Everything should pass.

## Rules

1. Timestamps are interpreted as UTC. Timestamps with an offset such as `+02:00` are rejected.
2. Corrections replace old rows.
3. Customer names are not stored.
4. Unknown dimension members are created with the name `Unknown`.
5. A rejected row is a row with at least one issue, conflicting duplicates included. `duplicate_counts` counts only identical duplicates, and those are also included in `rejected`.
6. The rejection rate tolerance is 50%. A file above it fails with exit code 27.
7. Ingested raw files stay immutable. A changed file is added as `<file_name>_run<run_id>`.
8. Identical files are skipped via checksum comparison. Identical rows inside a file are counted but stored once. If rows with the same key conflict, all rows with that key are quarantined, regardless of order.
9. Missing or malformed IDs are quarantined.
10. Rows missing from a corrected file are not deleted (for example, first file 100 rows, second file 98).
11. `run_id` in the fact table is the last run that actually changed that row.
12. Valid discount rates are `0`, `0.05`, `0.1` and `0.2`.
13. A missing date inside a backfill range is only a warning and does not change the exit code.
14. Duplicates are counted as rejected, but they do not count towards the 50% rejection tolerance.

## Design trade-offs

- **`discount_amount` is a rate, not an amount.** The task defines it as the total line discount. Here it is a rate (0, 0.05, 0.1, 0.2), so line revenue is `quantity * unit_price * (1 - discount_amount)`.
- **Rounding.** Revenue is rounded to cents per line (`NUMERIC(12,2)`, half away from zero). Views add up the rounded line values.
- **Table naming.** The fact table is called `fact_table`, where the task says `fact_order_line`.
- **The caller owns the transaction.** `ingest.py` loads staging, quarantine, dimensions and the fact table in one transaction and commits once at the end. The helper functions never commit, so a failed load leaves no partial warehouse data. The `run_audit` row is written separately, so failed runs are still recorded.
- **Views are plain views.** They are computed when read, never stored. They count completed orders only, and returns are reported separately. `average_order_value` returns `NULL` when there are no completed orders.
- **Unknown members** are created for unresolved references (for example a store missing from the reference data) instead of rejecting the row.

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