-- Operator-only, read-only. Use an authorized cross-workspace reporting role.
-- Gross recorded paid invoice amounts, grouped by currency and UTC month.
-- These are not net revenue, MRR, or proof of settlement after refunds.
WITH sources AS (
    SELECT workspace_id, min(name) AS source
    FROM telemetry
    WHERE name IN ('acquisition_hn','acquisition_reddit','acquisition_iceberg',
                   'acquisition_producthunt','acquisition_x','acquisition_linkedin',
                   'acquisition_directories','acquisition_general')
    GROUP BY workspace_id
    HAVING count(DISTINCT name) = 1
)
SELECT date_trunc('month', i.paid_at AT TIME ZONE 'UTC') AS paid_month_utc,
       coalesce(s.source, 'unattributed') AS source, i.provider, i.currency,
       count(DISTINCT i.workspace_id) AS billed_workspaces,
       count(*) AS recorded_paid_invoices, sum(i.minor_amount) AS gross_minor_units
FROM invoices i LEFT JOIN sources s ON s.workspace_id = i.workspace_id
GROUP BY 1, 2, 3, 4
ORDER BY 1 DESC, 2, 3, 4;
