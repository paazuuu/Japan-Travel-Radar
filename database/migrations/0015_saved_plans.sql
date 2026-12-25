-- Saved plans per account. A join table, so a plan opened from a shared link can
-- be saved by several people. Idempotent.
CREATE TABLE IF NOT EXISTS user_saved_plans (
    user_id    UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    plan_id    UUID NOT NULL REFERENCES travel_plans(id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, plan_id)
);
