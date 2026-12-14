ALTER TABLE api_keys ADD COLUMN scopes jsonb NOT NULL DEFAULT
  '["scans:read", "scans:create", "bundles:read", "monitors:read", "alerts:read", "reviews:read"]'::jsonb;
