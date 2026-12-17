CREATE TABLE scan_requests (
    workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    request_key uuid NOT NULL,
    request_hash text NOT NULL,
    run_id uuid NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY(workspace_id,request_key)
);
ALTER TABLE scan_requests ENABLE ROW LEVEL SECURITY;
ALTER TABLE scan_requests FORCE ROW LEVEL SECURITY;
CREATE POLICY workspace_scope ON scan_requests
    USING (workspace_id::text = current_setting('ledger.workspace', true))
    WITH CHECK (workspace_id::text = current_setting('ledger.workspace', true));
