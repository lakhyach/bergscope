-- Run against a disposable PostgreSQL database. Temporary tables shadow app tables.
BEGIN;
CREATE TEMP TABLE workspaces(id uuid, created_at timestamptz);
CREATE TEMP TABLE telemetry(workspace_id uuid, name text);
CREATE TEMP TABLE runs(workspace_id uuid, status text, changed_at timestamptz, report jsonb);
CREATE TEMP TABLE invoices(workspace_id uuid);
INSERT INTO workspaces VALUES
 ('00000000-0000-0000-0000-000000000001',now()-interval '40 days'),
 ('00000000-0000-0000-0000-000000000002',now()-interval '2 days');
INSERT INTO telemetry VALUES ('00000000-0000-0000-0000-000000000001','acquisition_hn');
INSERT INTO runs VALUES
 ('00000000-0000-0000-0000-000000000001','completed',now()-interval '39 days',
  '{"payload":{"source":"customer","coverageIssues":[]}}'),
 ('00000000-0000-0000-0000-000000000001','completed',now()-interval '32 days',
  '{"payload":{"source":"customer","coverageIssues":["gap"]}}'),
 ('00000000-0000-0000-0000-000000000001','completed',now()-interval '10 days',
  '{"payload":{"source":"customer","coverageIssues":[]}}'),
 ('00000000-0000-0000-0000-000000000002','completed',now(),
  '{"payload":{"source":"Synthetic sandbox","coverageIssues":[]}}');
INSERT INTO invoices VALUES ('00000000-0000-0000-0000-000000000001');
-- The test runner inserts the report as a temporary view here.
-- REPORT_VIEW
DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM cohort_report WHERE source='acquisition_hn'
      AND workspaces=1 AND complete_evidence_workspaces=1
      AND median_seconds_to_complete=86400 AND week_two_eligible=1 AND week_two_active=1
      AND week_five_eligible=1 AND week_five_active=1 AND recorded_paid_workspaces=1) THEN
    RAISE EXCEPTION 'Mature cohort metrics did not match fixture';
  END IF;
  IF NOT EXISTS (SELECT 1 FROM cohort_report WHERE source='unattributed'
      AND workspaces=1 AND complete_evidence_workspaces=0 AND week_two_eligible=0
      AND week_two_active=0 AND recorded_paid_workspaces=0) THEN
    RAISE EXCEPTION 'Synthetic or immature cohort was counted incorrectly';
  END IF;
END $$;
ROLLBACK;
