-- What to see, what to do and the story of a place, written from its official pages. Idempotent.
CREATE TABLE IF NOT EXISTS guides (
    spot_id     UUID PRIMARY KEY REFERENCES spots(id) ON DELETE CASCADE,
    topics      TEXT[] NOT NULL,                        -- 'culture:korea', 'sports:pool', 'history'
    lead        TEXT NOT NULL,
    highlights  JSONB NOT NULL DEFAULT '[]'::jsonb,     -- [{"name", "text"}]
    activities  JSONB NOT NULL DEFAULT '[]'::jsonb,
    story       TEXT,
    story_en    TEXT,
    sources     JSONB NOT NULL,                         -- [{"label", "url"}]
    as_of       DATE NOT NULL
);
