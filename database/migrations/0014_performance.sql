-- Speed: indexes behind /search, /rankings/* and the ranking job. Idempotent.

-- /search: fuzzy + substring matching on every searched column.
CREATE INDEX IF NOT EXISTS idx_spots_name_en_trgm
    ON spots USING GIN (name_en gin_trgm_ops);
CREATE INDEX IF NOT EXISTS idx_spots_description_trgm
    ON spots USING GIN (description gin_trgm_ops);
-- /search: exact AI-tag membership (tags ? 'x')
CREATE INDEX IF NOT EXISTS idx_spot_analyses_tags
    ON spot_analyses USING GIN (tags);

-- /rankings/{rising,new,seasonal,popular}: many spots share a component score, so
-- ties fall back to the overall score. The overall ranking already had an index.
CREATE INDEX IF NOT EXISTS idx_trend_scores_date_growth
    ON trend_scores (score_date, growth_score DESC, trend_score DESC);
CREATE INDEX IF NOT EXISTS idx_trend_scores_date_novelty
    ON trend_scores (score_date, novelty_score DESC, trend_score DESC);
CREATE INDEX IF NOT EXISTS idx_trend_scores_date_seasonality
    ON trend_scores (score_date, seasonality_score DESC, trend_score DESC);
CREATE INDEX IF NOT EXISTS idx_trend_scores_date_engagement
    ON trend_scores (score_date, engagement_score DESC, trend_score DESC);

-- /rankings/food: indexing the expression also gives the planner statistics on
-- how few spots have food tags, so it starts from those.
CREATE INDEX IF NOT EXISTS idx_spot_analyses_food_count
    ON spot_analyses (jsonb_array_length(food_tags));
