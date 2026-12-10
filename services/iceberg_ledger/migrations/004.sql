CREATE TABLE invitations (
    digest text PRIMARY KEY, workspace_id uuid NOT NULL REFERENCES workspaces ON DELETE CASCADE,
    recipient text NOT NULL, role text NOT NULL CHECK(role IN ('admin','member')),
    expires_at timestamptz NOT NULL DEFAULT now() + interval '72 hours'
);
CREATE INDEX invitations_workspace_recipient ON invitations(workspace_id,recipient);
