-- Where to leave the car near a place to eat, and all-you-can-eat restaurants. Idempotent.
CREATE TABLE IF NOT EXISTS car_parks (
    name          TEXT PRIMARY KEY,
    kind          TEXT NOT NULL CHECK (kind IN ('public', 'mall')),
    location      GEOGRAPHY(POINT, 4326) NOT NULL,
    capacity      INTEGER,
    fee           TEXT,      -- null: the source does not say
    free          TEXT,      -- what makes it free, such as shopping there
    hours         TEXT,
    note          TEXT,
    url           TEXT,      -- its own page
    source_url    TEXT NOT NULL,
    license_note  TEXT NOT NULL,
    as_of         DATE NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_car_parks_location ON car_parks USING GIST (location);

ALTER TABLE restaurants ADD COLUMN IF NOT EXISTS buffet BOOLEAN NOT NULL DEFAULT false;
