-- What a place means in history, at school and in the world, and for whom it is worth a visit
-- (collector/learn.py). Idempotent.
CREATE TABLE IF NOT EXISTS lessons (
    spot_id UUID PRIMARY KEY REFERENCES spots(id) ON DELETE CASCADE,
    data    JSONB NOT NULL,        -- an entry of collector/sources/data/learn.json, its school units written out
    as_of   DATE NOT NULL
);
