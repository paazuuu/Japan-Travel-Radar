-- What a visitor needs to know about an event besides its dates. Idempotent.
ALTER TABLE events ADD COLUMN IF NOT EXISTS venue      TEXT;
ALTER TABLE events ADD COLUMN IF NOT EXISTS time_text  TEXT;  -- e.g. 10:00〜16:00
ALTER TABLE events ADD COLUMN IF NOT EXISTS price_text TEXT;
-- status: published / hidden (by an admin) / removed (no longer in its source)
CREATE INDEX IF NOT EXISTS idx_events_end_at ON events (end_at);

-- The bundled sample listed 嵐山花灯路 for 2026, but it ended for good in 2021
-- (https://www.pref.kyoto.jp/kanko/news/2021/r3hanatouro.html).
UPDATE events SET status = 'removed'
 WHERE external_id = 'e-arashiyama-hanatouro' AND source_key IN ('events_seed', 'events_official')
   AND locked = false;
