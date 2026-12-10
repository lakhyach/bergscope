CREATE TABLE users (
    id uuid PRIMARY KEY, email text UNIQUE NOT NULL, password_hash text,
    github_id text UNIQUE, created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE workspaces (id uuid PRIMARY KEY, name text NOT NULL, created_at timestamptz NOT NULL DEFAULT now());
CREATE TABLE memberships (
    workspace_id uuid REFERENCES workspaces ON DELETE CASCADE,
    user_id uuid REFERENCES users ON DELETE CASCADE,
    role text NOT NULL CHECK (role IN ('owner','admin','member')),
    PRIMARY KEY(workspace_id,user_id)
);
CREATE INDEX memberships_user ON memberships(user_id);
CREATE TABLE sessions (
    digest text PRIMARY KEY, user_id uuid NOT NULL REFERENCES users ON DELETE CASCADE,
    expires_at timestamptz NOT NULL DEFAULT now() + interval '14 days'
);
CREATE TABLE api_keys (
    digest text PRIMARY KEY, workspace_id uuid NOT NULL REFERENCES workspaces ON DELETE CASCADE,
    created_by uuid NOT NULL REFERENCES users ON DELETE CASCADE,
    id uuid NOT NULL UNIQUE, label text NOT NULL, created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE monitors (
    workspace_id uuid NOT NULL REFERENCES workspaces ON DELETE CASCADE,
    id uuid NOT NULL, name text NOT NULL, config jsonb NOT NULL, schedule_hours int NOT NULL CHECK(schedule_hours BETWEEN 1 AND 168),
    next_run timestamptz NOT NULL DEFAULT now(), last_policy jsonb, enabled boolean NOT NULL DEFAULT true,
    PRIMARY KEY(workspace_id,id)
);
CREATE TABLE runs (
    workspace_id uuid NOT NULL REFERENCES workspaces ON DELETE CASCADE, id uuid NOT NULL,
    monitor_id uuid, kind text NOT NULL CHECK (kind IN ('offline','live','monitor')),
    status text NOT NULL CHECK (status IN ('queued','running','completed','failed')),
    bundle bytea, config jsonb, report jsonb, error text, attempt_token uuid,
    created_at timestamptz NOT NULL DEFAULT now(), changed_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY(workspace_id,id),
    FOREIGN KEY(workspace_id,monitor_id) REFERENCES monitors(workspace_id,id)
);
CREATE INDEX runs_pending ON runs(workspace_id,status,changed_at);
CREATE TABLE alerts (
    workspace_id uuid NOT NULL, run_id uuid NOT NULL, kind text NOT NULL,
    detail jsonb NOT NULL, created_at timestamptz DEFAULT now(),
    PRIMARY KEY(workspace_id,run_id,kind),
    FOREIGN KEY(workspace_id,run_id) REFERENCES runs(workspace_id,id) ON DELETE CASCADE
);
CREATE TABLE receipts (
    fingerprint text PRIMARY KEY, observed_at timestamptz NOT NULL DEFAULT now(),
    issued_at timestamptz NOT NULL, public_key text NOT NULL
);
CREATE TABLE telemetry (
    workspace_id uuid REFERENCES workspaces ON DELETE CASCADE,
    name text NOT NULL, happened_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX telemetry_workspace_date ON telemetry(workspace_id,happened_at);
CREATE TABLE billing_accounts (
    workspace_id uuid PRIMARY KEY REFERENCES workspaces ON DELETE CASCADE, provider text NOT NULL,
    subscription text NOT NULL, customer text, status text NOT NULL, plan text NOT NULL,
    event_time timestamptz NOT NULL
);
CREATE TABLE billing_events (
    provider text NOT NULL, provider_event text NOT NULL,
    received_at timestamptz NOT NULL DEFAULT now(), PRIMARY KEY(provider, provider_event)
);
CREATE TABLE invoices (
    workspace_id uuid NOT NULL REFERENCES workspaces ON DELETE CASCADE, provider text NOT NULL,
    provider_invoice text NOT NULL, currency text NOT NULL, minor_amount bigint NOT NULL,
    buyer_name text NOT NULL, tax_id text, paid_at timestamptz NOT NULL,
    PRIMARY KEY(workspace_id,provider,provider_invoice)
);
DO $$
DECLARE relation text;
BEGIN
    FOREACH relation IN ARRAY ARRAY['runs','monitors','alerts','billing_accounts','invoices'] LOOP
        EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', relation);
        EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY', relation);
        EXECUTE format(
            'CREATE POLICY workspace_scope ON %I USING (workspace_id::text = current_setting(''ledger.workspace'', true)) WITH CHECK (workspace_id::text = current_setting(''ledger.workspace'', true))', relation
        );
    END LOOP;
END $$;
