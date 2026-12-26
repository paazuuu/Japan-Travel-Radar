-- What the ranking filters by 食 and 交通手段; the worker keeps both up to date.
-- Kinds of food served within walking distance: fish, meat, local, vegetarian, vegan.
ALTER TABLE spots ADD COLUMN IF NOT EXISTS food_near TEXT[] NOT NULL DEFAULT '{}';
-- 'station': a short walk from a station; 'transit': by train and bus; NULL: not known.
ALTER TABLE spots ADD COLUMN IF NOT EXISTS car_free TEXT;
CREATE INDEX IF NOT EXISTS idx_spots_food_near ON spots USING gin (food_near);
