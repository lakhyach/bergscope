CREATE TABLE notification_preferences (
    workspace_id uuid NOT NULL,
    user_id uuid NOT NULL,
    email_alerts boolean NOT NULL DEFAULT false,
    updated_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (workspace_id, user_id),
    FOREIGN KEY (workspace_id, user_id)
        REFERENCES memberships(workspace_id, user_id) ON DELETE CASCADE
);

CREATE TABLE alert_deliveries (
    id uuid PRIMARY KEY,
    workspace_id uuid NOT NULL,
    run_id uuid NOT NULL,
    kind text NOT NULL,
    user_id uuid NOT NULL,
    status text NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'sending', 'sent', 'failed', 'cancelled')),
    attempt_count integer NOT NULL DEFAULT 0 CHECK (attempt_count >= 0),
    next_attempt_at timestamptz NOT NULL DEFAULT now(),
    claimed_at timestamptz,
    sent_at timestamptz,
    last_error text,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (workspace_id, run_id, kind, user_id),
    FOREIGN KEY (workspace_id, run_id, kind)
        REFERENCES alerts(workspace_id, run_id, kind) ON DELETE CASCADE,
    FOREIGN KEY (workspace_id, user_id)
        REFERENCES memberships(workspace_id, user_id) ON DELETE CASCADE
);

CREATE INDEX alert_deliveries_due
    ON alert_deliveries(workspace_id, next_attempt_at, created_at)
    WHERE status IN ('pending', 'sending');

DO $$
DECLARE relation text;
BEGIN
    FOREACH relation IN ARRAY ARRAY['notification_preferences','alert_deliveries'] LOOP
        EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', relation);
        EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY', relation);
        EXECUTE format(
            'CREATE POLICY workspace_scope ON %I USING (workspace_id::text = current_setting(''ledger.workspace'', true)) WITH CHECK (workspace_id::text = current_setting(''ledger.workspace'', true))', relation
        );
    END LOOP;
END $$;
