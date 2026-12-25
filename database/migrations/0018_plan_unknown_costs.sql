-- A plan item whose price is not known is stored as NULL, not as free (0).
ALTER TABLE travel_plan_items ALTER COLUMN estimated_cost DROP NOT NULL;
ALTER TABLE travel_plan_items ALTER COLUMN estimated_cost DROP DEFAULT;
