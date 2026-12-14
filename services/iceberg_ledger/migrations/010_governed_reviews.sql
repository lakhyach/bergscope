CREATE TABLE review_cases (
    workspace_id uuid NOT NULL,
    run_id uuid NOT NULL,
    id uuid NOT NULL UNIQUE,
    status text NOT NULL CHECK (status IN ('pending','approved','rejected','more_evidence')),
    report_fingerprint char(64) NOT NULL CHECK (report_fingerprint ~ '^[a-f0-9]{64}$'),
    assigned_to uuid REFERENCES users ON DELETE SET NULL,
    opened_by uuid REFERENCES users ON DELETE SET NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY(workspace_id,run_id),
    FOREIGN KEY(workspace_id,run_id) REFERENCES runs(workspace_id,id) ON DELETE CASCADE
);

CREATE TABLE review_events (
    id uuid PRIMARY KEY,
    workspace_id uuid NOT NULL,
    run_id uuid NOT NULL,
    actor_id uuid REFERENCES users ON DELETE SET NULL,
    event_type text NOT NULL CHECK (event_type IN ('opened','assigned','approved','rejected','request_evidence','reopened')),
    note text NOT NULL DEFAULT '',
    assigned_to uuid REFERENCES users ON DELETE SET NULL,
    report_fingerprint char(64) NOT NULL CHECK (report_fingerprint ~ '^[a-f0-9]{64}$'),
    created_at timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY(workspace_id,run_id) REFERENCES review_cases(workspace_id,run_id) ON DELETE CASCADE
);

CREATE INDEX review_events_case_created ON review_events(workspace_id,run_id,created_at);

DO $$
DECLARE relation text;
BEGIN
    FOREACH relation IN ARRAY ARRAY['review_cases','review_events'] LOOP
        EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', relation);
        EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY', relation);
        EXECUTE format(
            'CREATE POLICY workspace_scope ON %I USING (workspace_id::text = current_setting(''ledger.workspace'', true)) WITH CHECK (workspace_id::text = current_setting(''ledger.workspace'', true))', relation
        );
    END LOOP;
END $$;
