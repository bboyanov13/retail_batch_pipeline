CREATE TABLE IF NOT EXISTS run_audit (
    run_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    checksum VARCHAR(255) NOT NULL,
    status VARCHAR(25) NOT NULL DEFAULT 'running'
        CHECK (status IN ('running', 'success', 'failed', 'skipped')),
    row_counts BIGINT NOT NULL,
    ingestion_timestamp TIMESTAMPTZ NOT NULL DEFAULT now(),
    original_file VARCHAR(255) NOT NULL,
    accepted BIGINT,
    rejected BIGINT,
    duplicate_counts BIGINT,
    error_message TEXT
);