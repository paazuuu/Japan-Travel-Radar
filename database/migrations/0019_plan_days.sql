-- Plans over several days: which day an item belongs to (1 = the first).
ALTER TABLE travel_plan_items ADD COLUMN IF NOT EXISTS day INTEGER NOT NULL DEFAULT 1;
