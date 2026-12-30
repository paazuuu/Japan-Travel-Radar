-- Real places to eat: what the municipal lists say about them.
ALTER TABLE restaurants ADD COLUMN IF NOT EXISTS price_text  TEXT;
ALTER TABLE restaurants ADD COLUMN IF NOT EXISTS access_text TEXT;
ALTER TABLE restaurants ADD COLUMN IF NOT EXISTS hours_note  TEXT;
ALTER TABLE restaurants ADD COLUMN IF NOT EXISTS as_of       DATE;   -- when the list was last updated

-- A meal at a restaurant without a known price is planned with the visitor's own lunch budget.
ALTER TABLE travel_plan_items ADD COLUMN IF NOT EXISTS cost_assumed BOOLEAN NOT NULL DEFAULT false;

-- The bundled samples: ten invented places, and two real ones with invented prices.
DELETE FROM restaurants
 WHERE locked = false AND source_key IS NULL
   AND source_id IN (SELECT id FROM sources WHERE source_name = 'Manual seed (MVP1 curated Kansai set)');
