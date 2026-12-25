-- Results of the automatic backups, shown on the admin page. Idempotent.
CREATE TABLE IF NOT EXISTS backup_runs (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    finished_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    status      TEXT NOT NULL CHECK (status IN ('ok', 'failed')),
    file        TEXT,
    size_bytes  BIGINT,
    message     TEXT
);
CREATE INDEX IF NOT EXISTS idx_backup_runs_finished ON backup_runs (finished_at DESC);
