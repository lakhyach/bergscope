CREATE TABLE workspace_plan_scopes (
    workspace_id uuid PRIMARY KEY REFERENCES workspaces ON DELETE CASCADE,
    bucket text NOT NULL,
    prefix text NOT NULL,
    bound_at timestamptz NOT NULL DEFAULT now()
);

ALTER TABLE workspace_plan_scopes ENABLE ROW LEVEL SECURITY;
ALTER TABLE workspace_plan_scopes FORCE ROW LEVEL SECURITY;
CREATE POLICY workspace_scope ON workspace_plan_scopes
    USING (workspace_id::text = current_setting('ledger.workspace', true))
    WITH CHECK (workspace_id::text = current_setting('ledger.workspace', true));
