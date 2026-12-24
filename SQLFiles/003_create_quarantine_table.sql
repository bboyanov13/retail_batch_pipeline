CREATE TABLE IF NOT EXISTS quarantine_table (
    line_number BIGINT,
    run_id BIGINT REFERENCES run_audit(run_id),
    reason VARCHAR(255) NOT NULL,
    contents TEXT NOT NULL,
    PRIMARY KEY (run_id, line_number, reason)
);