ALTER TABLE monitors ADD COLUMN storage_alert_min_bytes bigint NOT NULL DEFAULT 0
    CHECK (storage_alert_min_bytes BETWEEN 0 AND 9007199254740991);
