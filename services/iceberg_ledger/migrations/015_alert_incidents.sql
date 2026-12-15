CREATE TABLE alert_incidents (
    id uuid PRIMARY KEY,
    workspace_id uuid NOT NULL,
    monitor_id uuid NOT NULL,
    kind text NOT NULL,
    status text NOT NULL DEFAULT 'open'
        CHECK (status IN ('open', 'acknowledged', 'resolved')),
    first_seen_at timestamptz NOT NULL DEFAULT now(),
    last_seen_at timestamptz NOT NULL DEFAULT now(),
    resolved_at timestamptz,
    occurrence_count integer NOT NULL DEFAULT 1 CHECK (occurrence_count > 0),
    latest_run_id uuid NOT NULL,
    acknowledged_at timestamptz,
    acknowledged_by uuid REFERENCES users ON DELETE SET NULL,
    FOREIGN KEY (workspace_id, monitor_id) REFERENCES monitors(workspace_id, id) ON DELETE CASCADE,
    FOREIGN KEY (workspace_id, latest_run_id) REFERENCES runs(workspace_id, id) ON DELETE CASCADE,
    UNIQUE (workspace_id, id)
);

CREATE UNIQUE INDEX alert_incidents_one_active_kind
    ON alert_incidents(workspace_id, monitor_id, kind)
    WHERE status IN ('open', 'acknowledged');
CREATE INDEX alert_incidents_workspace_recent
    ON alert_incidents(workspace_id, last_seen_at DESC);

CREATE TABLE alert_incident_events (
    workspace_id uuid NOT NULL,
    incident_id uuid NOT NULL,
    run_id uuid NOT NULL,
    kind text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (workspace_id, run_id, kind),
    FOREIGN KEY (workspace_id, incident_id) REFERENCES alert_incidents(workspace_id, id) ON DELETE CASCADE,
    FOREIGN KEY (workspace_id, run_id, kind) REFERENCES alerts(workspace_id, run_id, kind) ON DELETE CASCADE
);
CREATE INDEX alert_incident_events_incident_recent
    ON alert_incident_events(workspace_id, incident_id, created_at DESC);

CREATE INDEX alerts_workspace_created
    ON alerts(workspace_id, created_at DESC);

-- Fold the alert window already exposed by the workspace API into incidents
-- so the summary count remains correct immediately after the migration.
WITH recent AS (
    SELECT a.workspace_id,a.run_id,a.kind,COALESCE(a.created_at,now()) AS created_at,r.monitor_id
    FROM workspaces w
    CROSS JOIN LATERAL (
        SELECT workspace_id,run_id,kind,created_at
        FROM alerts WHERE workspace_id=w.id
        ORDER BY created_at DESC NULLS LAST,run_id DESC LIMIT 100
    ) a
    JOIN runs r ON r.workspace_id=a.workspace_id AND r.id=a.run_id
    WHERE r.monitor_id IS NOT NULL AND NOT EXISTS (
        SELECT 1 FROM alerts acknowledged
        WHERE acknowledged.workspace_id=a.workspace_id AND acknowledged.run_id=a.run_id
          AND acknowledged.kind=a.kind AND acknowledged.acknowledged_at IS NOT NULL
    )
), grouped AS (
    SELECT workspace_id,monitor_id,kind,min(created_at) AS first_seen_at,max(created_at) AS last_seen_at,
           count(*)::integer AS occurrence_count,
           (array_agg(run_id ORDER BY created_at DESC,run_id DESC))[1] AS latest_run_id
    FROM recent GROUP BY workspace_id,monitor_id,kind
), created AS (
    INSERT INTO alert_incidents(id,workspace_id,monitor_id,kind,status,first_seen_at,last_seen_at,
                                occurrence_count,latest_run_id)
    SELECT gen_random_uuid(),workspace_id,monitor_id,kind,'open',first_seen_at,last_seen_at,
           occurrence_count,latest_run_id FROM grouped
    RETURNING workspace_id,id,monitor_id,kind
)
INSERT INTO alert_incident_events(workspace_id,incident_id,run_id,kind,created_at)
SELECT c.workspace_id,c.id,r.run_id,r.kind,r.created_at
FROM created c
JOIN recent r ON r.workspace_id=c.workspace_id AND r.monitor_id=c.monitor_id AND r.kind=c.kind;

DO $$
DECLARE relation text;
BEGIN
    FOREACH relation IN ARRAY ARRAY['alert_incidents','alert_incident_events'] LOOP
        EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', relation);
        EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY', relation);
        EXECUTE format(
            'CREATE POLICY workspace_scope ON %I USING (workspace_id::text = current_setting(''ledger.workspace'', true)) WITH CHECK (workspace_id::text = current_setting(''ledger.workspace'', true))', relation
        );
    END LOOP;
END $$;
