CREATE INDEX telemetry_name_workspace_date ON telemetry(name,workspace_id,happened_at);

CREATE VIEW ledger_weekly_activation AS
SELECT date_trunc('week', w.created_at)::date AS cohort,
       count(*) AS workspaces,
       count(*) FILTER (WHERE first_scan IS NOT NULL) AS activated,
       round(avg(extract(epoch FROM (first_scan - w.created_at))))::bigint AS mean_seconds_to_value,
       count(*) FILTER (WHERE week_two) AS week_two_engaged,
       count(*) FILTER (WHERE week_five) AS week_five_engaged
FROM workspaces w
LEFT JOIN LATERAL (
    SELECT min(happened_at) AS first_scan,
           bool_or(happened_at >= w.created_at + interval '7 days'
               AND happened_at < w.created_at + interval '14 days') AS week_two,
           bool_or(happened_at >= w.created_at + interval '28 days'
               AND happened_at < w.created_at + interval '35 days') AS week_five
    FROM telemetry
    WHERE workspace_id=w.id AND name='scan_completed'
) activity ON true
GROUP BY 1 ORDER BY 1;
