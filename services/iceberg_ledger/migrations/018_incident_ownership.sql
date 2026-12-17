ALTER TABLE alert_incidents ADD COLUMN assigned_to uuid REFERENCES users(id) ON DELETE SET NULL;
ALTER TABLE alert_incidents ADD COLUMN assigned_at timestamptz;
CREATE TABLE incident_assignments (
    id uuid PRIMARY KEY,
    workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    incident_id uuid NOT NULL,
    actor_id uuid REFERENCES users(id) ON DELETE SET NULL,
    assignee_id uuid REFERENCES users(id) ON DELETE SET NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY(workspace_id,incident_id) REFERENCES alert_incidents(workspace_id,id) ON DELETE CASCADE
);
CREATE INDEX incident_assignments_recent ON incident_assignments(workspace_id,incident_id,created_at DESC);
ALTER TABLE incident_assignments ENABLE ROW LEVEL SECURITY;
ALTER TABLE incident_assignments FORCE ROW LEVEL SECURITY;
CREATE POLICY workspace_scope ON incident_assignments
    USING (workspace_id::text = current_setting('ledger.workspace', true))
    WITH CHECK (workspace_id::text = current_setting('ledger.workspace', true));
