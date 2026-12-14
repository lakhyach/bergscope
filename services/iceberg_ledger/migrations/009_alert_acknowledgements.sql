ALTER TABLE alerts ADD COLUMN acknowledged_at timestamptz;
ALTER TABLE alerts ADD COLUMN acknowledged_by uuid REFERENCES users ON DELETE SET NULL;

CREATE INDEX alerts_open_workspace_created
    ON alerts(workspace_id, created_at DESC)
    WHERE acknowledged_at IS NULL;
