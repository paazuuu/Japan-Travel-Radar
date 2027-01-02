-- Cycling routes and the views worth riding to, written from official pages (collector/rides.py). Idempotent.
CREATE TABLE IF NOT EXISTS rides (
    id      TEXT PRIMARY KEY,
    kind    TEXT NOT NULL CHECK (kind IN ('route', 'view')),
    sort    INTEGER NOT NULL,
    data    JSONB NOT NULL,                     -- an entry of collector/sources/data/rides.json
    path    GEOGRAPHY(Geometry, 4326),          -- the official line, or else the points that are known
    as_of   DATE NOT NULL
);

ALTER TABLE watched_pages DROP CONSTRAINT IF EXISTS watched_pages_kind_check;
ALTER TABLE watched_pages ADD CONSTRAINT watched_pages_kind_check CHECK (kind IN ('place', 'event', 'manual', 'eatery', 'ride'));
