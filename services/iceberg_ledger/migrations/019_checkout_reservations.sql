CREATE TABLE checkout_reservations (
    workspace_id uuid PRIMARY KEY REFERENCES workspaces(id) ON DELETE CASCADE,
    id uuid NOT NULL UNIQUE,
    provider text NOT NULL,
    plan text NOT NULL,
    checkout_url text,
    expires_at timestamptz NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);
ALTER TABLE checkout_reservations ENABLE ROW LEVEL SECURITY;
ALTER TABLE checkout_reservations FORCE ROW LEVEL SECURITY;
CREATE POLICY workspace_scope ON checkout_reservations
    USING (workspace_id::text = current_setting('ledger.workspace', true))
    WITH CHECK (workspace_id::text = current_setting('ledger.workspace', true));
