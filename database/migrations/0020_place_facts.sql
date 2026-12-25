-- Opening hours, admission and photo credits, each with where it came from.
ALTER TABLE spots ADD COLUMN IF NOT EXISTS opening_hours  TEXT;   -- OpenStreetMap syntax: "Tu-Su 09:00-17:00"
ALTER TABLE spots ADD COLUMN IF NOT EXISTS hours_note     TEXT;   -- as published: "年末年始は休館"
ALTER TABLE spots ADD COLUMN IF NOT EXISTS price_text     TEXT;   -- as published: "大人600円、中学生以下無料"
ALTER TABLE spots ADD COLUMN IF NOT EXISTS image_page_url TEXT;   -- the photo's own page, for the credit
ALTER TABLE spots ADD COLUMN IF NOT EXISTS wikidata_id    TEXT;
ALTER TABLE spots ADD COLUMN IF NOT EXISTS fame           INTEGER; -- number of Wikipedia languages covering it
-- What the collector filled in: {"price": {"source": "...", "url": "...", "at": "2026-12-25"}, ...}.
-- It only ever fills blanks and refreshes what is listed here.
ALTER TABLE spots ADD COLUMN IF NOT EXISTS facts JSONB NOT NULL DEFAULT '{}'::jsonb;
CREATE INDEX IF NOT EXISTS idx_spots_wikidata ON spots (wikidata_id) WHERE wikidata_id IS NOT NULL;

ALTER TABLE restaurants ADD COLUMN IF NOT EXISTS opening_hours TEXT;

-- Photos taken over without the author or licence cannot be credited, so they go;
-- the collector finds properly credited ones.
UPDATE spots SET image_url = NULL, image_license = NULL
 WHERE locked = false AND image_url IS NOT NULL
   AND image_license IN ('See source (OSM tag / Wikimedia Commons)', 'Wikimedia Commons (see file page for license)');
UPDATE restaurants SET image_url = NULL
 WHERE locked = false AND source_key = 'osm_restaurants' AND image_url IS NOT NULL AND image_license IS NULL;
-- An item's page at the source was also filed as its official site.
UPDATE spots SET official_url = NULL WHERE locked = false AND source_key = 'osm_overpass' AND official_url = source_url;
-- A photo credit without a photo.
UPDATE spots SET image_license = NULL WHERE image_url IS NULL AND image_license IS NOT NULL;
