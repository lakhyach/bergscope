-- Operator-only, read-only PostgreSQL report. Run with an authorized reporting
-- role that can read all workspace rows under the applicable RLS policies.
-- Counts workspaces, not people. Retained scans can be deleted; attribution
-- requires consent and is self-reported. No invoice amounts or identities.
WITH sources AS (
    SELECT workspace_id, min(name) AS source
    FROM telemetry
    WHERE name IN ('acquisition_hn','acquisition_reddit','acquisition_iceberg',
                   'acquisition_producthunt','acquisition_x','acquisition_linkedin',
                   'acquisition_directories','acquisition_general')
    GROUP BY workspace_id
    HAVING count(DISTINCT name) = 1
), outcomes AS (
    SELECT w.id, coalesce(s.source, 'unattributed') AS source,
           EXISTS (SELECT 1 FROM runs r WHERE r.workspace_id = w.id AND r.status = 'completed'
                   AND r.report->'payload'->>'source' IS NOT NULL
                   AND r.report->'payload'->>'source' <> 'Synthetic sandbox') AS activated,
           EXISTS (SELECT 1 FROM telemetry t WHERE t.workspace_id = w.id
                   AND t.name = 'upgrade_completed') AS ever_upgraded,
           EXISTS (SELECT 1 FROM billing_accounts b WHERE b.workspace_id = w.id
                   AND b.status IN ('active','trialing','on_trial','trial')) AS active_or_trial
    FROM workspaces w LEFT JOIN sources s ON s.workspace_id = w.id
)
SELECT source, count(*) AS workspaces,
       count(*) FILTER (WHERE activated) AS retained_customer_scan_workspaces,
       count(*) FILTER (WHERE ever_upgraded) AS ever_upgraded_workspaces,
       count(*) FILTER (WHERE active_or_trial) AS active_or_trial_workspaces
FROM outcomes GROUP BY source ORDER BY source;
