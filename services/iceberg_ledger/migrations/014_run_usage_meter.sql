-- Keep the minimum information needed to enforce monthly plan allowances.
-- This ledger intentionally has no run_id FK so deleting evidence cannot refund usage.
CREATE TABLE run_usage (
    id uuid PRIMARY KEY,
    workspace_id uuid NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX run_usage_monthly
    ON run_usage(workspace_id, created_at);

-- Preserve quota and historical aggregate activity when upgrading. `run_requested`
-- is written in the same transaction as accepted scans and survives run deletion.
INSERT INTO run_usage(id, workspace_id, created_at)
SELECT gen_random_uuid(), workspace_id, happened_at
FROM telemetry
WHERE name = 'run_requested' AND workspace_id IS NOT NULL;

ALTER TABLE run_usage ENABLE ROW LEVEL SECURITY;
ALTER TABLE run_usage FORCE ROW LEVEL SECURITY;
CREATE POLICY workspace_scope ON run_usage
    USING (workspace_id::text = current_setting('ledger.workspace', true))
    WITH CHECK (workspace_id::text = current_setting('ledger.workspace', true));
