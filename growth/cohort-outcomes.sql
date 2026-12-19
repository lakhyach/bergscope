-- Operator-only, read-only. Run in an authorized reporting environment.
-- UTC signup-week cohorts; retained scans can disappear after customer deletion.
-- Excludes synthetic reports and counts workspaces, not people.
WITH sources AS (
    SELECT workspace_id, min(name) AS source
    FROM telemetry
    WHERE name IN ('acquisition_hn','acquisition_reddit','acquisition_iceberg',
                   'acquisition_producthunt','acquisition_x','acquisition_linkedin',
                   'acquisition_directories','acquisition_general')
    GROUP BY workspace_id HAVING count(DISTINCT name)=1
), first_runs AS (
    SELECT workspace_id, min(changed_at) AS first_complete
    FROM runs
    WHERE status='completed' AND report->'payload'->>'source' IS NOT NULL
      AND report->'payload'->>'source' <> 'Synthetic sandbox'
      AND CASE WHEN jsonb_typeof(report->'payload'->'coverageIssues')='array'
               THEN jsonb_array_length(report->'payload'->'coverageIssues')=0 ELSE false END
      AND coalesce(report->'payload'->'options'->>'lifecycle_pending','false')='false'
    GROUP BY workspace_id
), outcomes AS (
    SELECT w.id, date_trunc('week', w.created_at AT TIME ZONE 'UTC') AS signup_week,
           coalesce(s.source,'unattributed') AS source,
           w.created_at, f.first_complete,
           EXISTS (SELECT 1 FROM runs r WHERE r.workspace_id=w.id AND r.status='completed'
             AND r.report->'payload'->>'source' IS NOT NULL
             AND r.report->'payload'->>'source' <> 'Synthetic sandbox'
             AND r.changed_at >= w.created_at + interval '7 days'
             AND r.changed_at < w.created_at + interval '14 days') AS week_two,
           EXISTS (SELECT 1 FROM runs r WHERE r.workspace_id=w.id AND r.status='completed'
             AND r.report->'payload'->>'source' IS NOT NULL
             AND r.report->'payload'->>'source' <> 'Synthetic sandbox'
             AND r.changed_at >= w.created_at + interval '28 days'
             AND r.changed_at < w.created_at + interval '35 days') AS week_five,
           EXISTS (SELECT 1 FROM invoices i WHERE i.workspace_id=w.id) AS recorded_paid_invoice
    FROM workspaces w LEFT JOIN sources s ON s.workspace_id=w.id
    LEFT JOIN first_runs f ON f.workspace_id=w.id
)
SELECT signup_week, source, count(*) AS workspaces,
       count(*) FILTER (WHERE first_complete IS NOT NULL) AS complete_evidence_workspaces,
       percentile_cont(0.5) WITHIN GROUP (ORDER BY extract(epoch FROM (first_complete-created_at)))
           FILTER (WHERE first_complete IS NOT NULL) AS median_seconds_to_complete,
       count(*) FILTER (WHERE created_at <= now()-interval '14 days') AS week_two_eligible,
       count(*) FILTER (WHERE created_at <= now()-interval '14 days' AND week_two) AS week_two_active,
       count(*) FILTER (WHERE created_at <= now()-interval '35 days') AS week_five_eligible,
       count(*) FILTER (WHERE created_at <= now()-interval '35 days' AND week_five) AS week_five_active,
       count(*) FILTER (WHERE recorded_paid_invoice) AS recorded_paid_workspaces
FROM outcomes GROUP BY signup_week,source ORDER BY signup_week DESC,source;
