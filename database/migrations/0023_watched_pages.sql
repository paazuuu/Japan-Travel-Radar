-- The official pages behind the prices, hours and events, so that a change on one is noticed. Idempotent.
CREATE TABLE IF NOT EXISTS watched_pages (
    url        TEXT PRIMARY KEY,
    kind       TEXT NOT NULL CHECK (kind IN ('place', 'event', 'manual')),  -- manual: a person has to look
    names      TEXT[] NOT NULL,
    note       TEXT,
    checked_on DATE,             -- when a person last compared it with the site
    lines      TEXT[],           -- what it said then about prices, times and closures
    now_lines  TEXT[],           -- what it says since it changed; null while it is the same
    changed_at TIMESTAMPTZ,
    read_at    TIMESTAMPTZ,      -- when it was last asked for
    problem    TEXT              -- why it could not be read
);

-- "Update everything now" on the admin page; the collector looks for these.
CREATE TABLE IF NOT EXISTS collect_requests (
    id           BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    requested_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    started_at   TIMESTAMPTZ,
    finished_at  TIMESTAMPTZ
);
