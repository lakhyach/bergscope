# Show HN

Title: Show HN: Verify Iceberg deletes against S3 versions with a read-only Inspector

We built an Inspector for a failure that is easy to miss: the Iceberg job says it purged data, yet a retained snapshot or a noncurrent S3 version still holds an object. The sandbox uses synthetic Avro manifests and inventories. Run it at {{site}}/#sandbox and inspect the signed sample at {{site}}/reports/polaris.

The core walks table metadata, manifest lists, and actual Avro entries, then reconciles paths with versions. A delete marker alone does not establish absence. The JSON envelope commits to the observed scope and report payload. The verifier is at {{site}}/verify. We are looking for feedback on edge cases around retained tags and checking ownership in shared prefixes.

# r/dataengineering

Title: How do you independently check an Iceberg purge after snapshot expiry?

Following up on a class of failure where maintenance status is green and leftovers are visible only in object versions or bucket inventory. I’m building a read-only verifier and put together three replayable fixtures at {{site}}/#sandbox. If sharing a linked tool is allowed here, I’d appreciate feedback on how you compare the retained snapshots with versioned buckets and how you treat unknown scope. I’m affiliated with the project.

# Apache Iceberg community

In whichever venue permits relevant external tooling: I’m implementing a read-only metadata Inspector and comparing its results with object versions. I’d appreciate pointers to public fixtures with historical, referenced delete manifests and cursor or partition evolution cases. Synthetic example and source bundle at https://bergscope.com/reports/polaris. Affiliation: Bergscope maintainer.

# Product Hunt

Tagline: Find wasted Iceberg storage and verify deletion

Maker comment: We built Bergscope for teams that have a completed cleanup job and still need to answer whether a file version survived. Start with the no-login sandbox, download the signed JSON, then verify it as a reviewer. The metadata-only Inspector is the next step if you want to try a real scope privately. We’d like to hear which case you inspect most often. https://bergscope.com

Launch-day plan: Publish during the chosen Product Hunt window. Monitor moderation and answer product questions during the first hours, then follow up with users who opted in. Use the public report and benchmark to address technical questions.

# X

1. Iceberg reports successful cleanup. S3 shows a delete marker. Can the old version still exist? Try the versioning case at {{site}}/#sandbox.
2. We compare retained snapshot references with live object versions and surface coverage gaps in the signed output. Inspect the lineage at {{site}}/reports/versioning.
3. The Inspector runs locally on metadata only. The report verifier is public at {{site}}/verify.

# LinkedIn

Storage and privacy teams often need different evidence from the same Iceberg maintenance job. One wants bytes and monthly cost. The other wants to know whether any in-scope version still exists. Bergscope checks both from metadata and version listings. The synthetic sandbox is available at https://bergscope.com/#sandbox. I’m looking for data-platform leads who already have a repeat purge review process and are willing to time a comparison.

# Developer directories

Name: Bergscope
Category: Data infrastructure / Apache Iceberg / storage observability
Description: Read-only Apache Iceberg and S3 version reconciliation for orphan cost estimates and signed deletion evidence. Includes a no-login interactive sandbox and installable Inspector CLI.
Public URL: {{site}}
