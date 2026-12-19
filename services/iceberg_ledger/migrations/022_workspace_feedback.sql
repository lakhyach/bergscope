CREATE TABLE workspace_feedback (
    id uuid PRIMARY KEY,
    workspace_id uuid NOT NULL,
    run_id uuid NOT NULL,
    user_id uuid REFERENCES users(id) ON DELETE SET NULL,
    rating integer CHECK (rating BETWEEN 1 AND 5),
    message text NOT NULL CHECK (char_length(message) BETWEEN 12 AND 3000),
    created_at timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (workspace_id, run_id) REFERENCES runs(workspace_id, id) ON DELETE CASCADE,
    UNIQUE (workspace_id, run_id, user_id)
);
ALTER TABLE workspace_feedback ENABLE ROW LEVEL SECURITY;
ALTER TABLE workspace_feedback FORCE ROW LEVEL SECURITY;
CREATE POLICY workspace_scope ON workspace_feedback
    USING (workspace_id::text = current_setting('ledger.workspace', true))
    WITH CHECK (workspace_id::text = current_setting('ledger.workspace', true));
