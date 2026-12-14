ALTER TABLE api_keys ADD COLUMN request_count bigint NOT NULL DEFAULT 0
  CHECK (request_count >= 0);
