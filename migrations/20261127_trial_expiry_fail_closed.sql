-- Backfill only missing trial expirations from the existing trial start date.
-- A trial without either timestamp stays NULL and remains denied by application guards.
UPDATE tenants
SET trial_expires_at = DATE_ADD(COALESCE(trial_started_at, created_at), INTERVAL 7 DAY)
WHERE plano = 'trial'
  AND trial_expires_at IS NULL
  AND COALESCE(trial_started_at, created_at) IS NOT NULL;
