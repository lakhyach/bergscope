CREATE TABLE meter_outbox (
    workspace_id uuid NOT NULL, run_id uuid NOT NULL,
    status text NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','sent')),
    created_at timestamptz DEFAULT now(),
    PRIMARY KEY(workspace_id,run_id),
    FOREIGN KEY(workspace_id,run_id) REFERENCES runs(workspace_id,id) ON DELETE CASCADE
);
ALTER TABLE meter_outbox ENABLE ROW LEVEL SECURITY;
ALTER TABLE meter_outbox FORCE ROW LEVEL SECURITY;
CREATE POLICY workspace_scope ON meter_outbox
    USING (workspace_id::text = current_setting('ledger.workspace', true))
    WITH CHECK (workspace_id::text = current_setting('ledger.workspace', true));
CREATE INDEX meter_outbox_pending ON meter_outbox(workspace_id,status,created_at);
