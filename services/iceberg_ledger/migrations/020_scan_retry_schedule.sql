ALTER TABLE runs ADD COLUMN retry_count integer NOT NULL DEFAULT 0 CHECK (retry_count >= 0);
ALTER TABLE runs ADD COLUMN retry_after timestamptz;
CREATE INDEX runs_queued_retry ON runs(workspace_id,retry_after) WHERE status='queued';
