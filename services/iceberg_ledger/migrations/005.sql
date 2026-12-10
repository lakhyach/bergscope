CREATE TABLE billing_profiles (
    workspace_id uuid PRIMARY KEY REFERENCES workspaces ON DELETE CASCADE,
    buyer_name text NOT NULL, tax_id text, country char(2) NOT NULL
);
ALTER TABLE billing_profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE billing_profiles FORCE ROW LEVEL SECURITY;
CREATE POLICY workspace_scope ON billing_profiles
    USING (workspace_id::text = current_setting('ledger.workspace', true))
    WITH CHECK (workspace_id::text = current_setting('ledger.workspace', true));
