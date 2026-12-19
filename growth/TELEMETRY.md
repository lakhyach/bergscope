# Metrics to use in a pilot

- **Activation:** workspace created → first `scan_completed`. Time to value uses elapsed time between those records.
- **Activity:** scan completions by calendar day and count of distinct active days and weeks in the workspace.
- **Conversion:** `upgrade_started` on hosted checkout, `upgrade_completed` on an authoritative mapped active subscription transition.
- **Retention:** group workspaces by signup week and count which have a completed scan in days 7–13 and 28–34. Treat any observation before the cohort closes as incomplete.
- **Coverage:** report partial scans and complete sessions across observed scope. Separate offline operator-supplied bundles from live acquisitions.
- **Cost value:** compare measured candidate bytes and region-specific rates against the actual monthly bill, then measure acknowledged recovery after the customer acts. Estimates in the scanner are prospective.
- **Demo traffic:** synthetic scans and any browser test activity never count as paid traction.
- **Acquisition:** consented launch links attach an allowlisted source to password or GitHub signup as an `acquisition_<source>` event. GitHub carries the source in a short-lived cookie bound to OAuth state. Missing consent, unsupported campaigns and older signups remain unattributed. Join the workspace to non-synthetic completed scans and authoritative subscription transitions to assess downstream outcomes; source labels are self-reported and not proof of causality.

The workspace dashboard derives activity from PostgreSQL events. The investor room uses a separate actuals column with no inferred paid customers, revenue or retention.

Operators can run `growth/acquisition-report.sql` using an authorized cross-workspace reporting role. It returns aggregate workspace counts by source, retained non-synthetic completed scans, recorded upgrades and current active/trial subscriptions. RLS may hide rows for other roles. Active/trial is not settled revenue, and deleted scans or missing consent reduce attribution coverage. Reconcile paid revenue with settled invoices separately.

`growth/paid-revenue-report.sql` groups recorded paid invoice amounts by UTC month,
source, provider and currency. Amounts remain in each currency's minor units.
This gross view excludes refunds, fees, tax adjustments and exchange-rate conversion.
Reconcile against provider settlement and refund records before reporting net revenue.
Use a restricted reporting environment for low-count groups.

`growth/cohort-outcomes.sql` adds signup-week and acquisition-source cohorts,
median time to the first retained coverage-complete non-synthetic report, and
week-two/week-five repeat usage. Eligible denominators include only workspaces
old enough to finish each window. Repeat activity requires a completed
non-synthetic run, even if its coverage was incomplete. Paid workspaces have a
recorded invoice, not necessarily net settled revenue. Deleted reports reduce
observed activation and retention. Suppress small cohorts before sharing.
