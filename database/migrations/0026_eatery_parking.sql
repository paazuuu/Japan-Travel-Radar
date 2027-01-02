-- Whether a place to eat has its own parking, and a watch on the pages behind the eateries checked by hand. Idempotent.
ALTER TABLE restaurants ADD COLUMN IF NOT EXISTS parking TEXT CHECK (parking IN ('own', 'partner', 'none'));  -- null: not known
ALTER TABLE restaurants ADD COLUMN IF NOT EXISTS parking_text TEXT;

ALTER TABLE watched_pages DROP CONSTRAINT IF EXISTS watched_pages_kind_check;
ALTER TABLE watched_pages ADD CONSTRAINT watched_pages_kind_check CHECK (kind IN ('place', 'event', 'manual', 'eatery'));
