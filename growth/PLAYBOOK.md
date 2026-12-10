# Design-partner acquisition

## Ideal buyer

Target a US or EU Head of Data Platform, storage FinOps lead, or technical privacy owner at a B2B data company using Iceberg on S3 with a repeat retention or purge workflow. Prefer multiple tenants, versioned buckets, petabyte-scale or distributed warehouse ownership, regular audit evidence requests, and a funded operator. Disqualify prospects where the customer already has independent version-level evidence, uses only a small disposable sandbox, or cannot identify all owners of the scan prefix.

## Positioning and funnel

Lead with an orphan-cost estimate and use the same run as evidence for completed retention cases. Post a sample report that reviewers can independently verify. Conversion sequence: sample scan → workspace → first finished upload → live read-only monitor → second distinct-week run → paid design partner. Count activation only after a private scan completes. Use scope eligible for recovery and gaps resolved as adoption measurements. Schedule outreach only where contacts reasonably expect it and honor opt-outs. No customer testimonial, recovery claim or logo slot is filled until approved with evidence.

## Outbound templates

**Initial technical note**

Subject: Checking what survives an Iceberg purge

Hi {{first_name}}, I saw {{public_trigger}} on your data stack. Bergscope checks retained snapshots and S3 object versions after an existing maintenance job. We can start with an exported metadata bundle and give you a file-level readout plus a signed workpaper. Would a 20-minute review of a known purge be useful?

**Follow-up after an expressed interest**

Subject: Example workpaper and replay fixture

Here are the [sample report]({{sample_url}}) and [verifier]({{verifier_url}}). A pilot starts with a known retained object and a known absent one. We also estimate charges from your actual storage-class rates. If you already get equivalent independent evidence from your current tools, I’d like to understand where that workflow works well.

**Professional DM**

I’m working on a narrow Iceberg/S3 retention verifier. I’m looking for platform teams that already run purge jobs and still reconcile versions or evidence by hand. The first run accepts metadata only. Happy to share the example if this is something your team handles.

## Discovery and demo

Ask for the last cleanup ticket, who signed it off, what a successful run did and did not prove, and which tables and buckets remain in scope. Ask them to share actual timing for engineer and reviewer steps and storage estimates for unexplained bytes. Compare against current tooling. Show the synthetic trap, upload a nonproduction bundle, inspect one file's lineage, export JSON/PDF, verify the fingerprint, and review the live role policy only if their team wants continued monitoring. Close the call by agreeing on pass/fail criteria for a 30-day paid pilot.

## Lifecycle copy

| Trigger | In-app milestone / transactional template |
| --- | --- |
| Workspace created | Subject: Your first Iceberg evidence run. Download the sample bundle or capture your own. The checklist completes after an analysis finishes. |
| First run complete | Subject: Your Iceberg workpaper is ready. Review the coverage field and keep the signed JSON alongside your source ZIP. |
| Monitor detects drift | Subject: An Iceberg retention setting changed. Open the recorded run to see which tables changed and whether the scan was complete. |
| Explorer run allowance reached | Subject: Your workspace reached its monthly scan allowance. Review your workspaces and compare Platform to your expected monthly scans. |

Templates are staged copy. Send only expected transactional mail after configuring a verified sender, subscription preferences and provider retries.
