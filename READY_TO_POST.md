# Bergscope — ready-to-post launch sheet

**Live app:** <https://bergscope.com>  
**Try the sandbox:** <https://bergscope.com/#sandbox>  
**Sample report:** <https://bergscope.com/reports/polaris>  
**Public verifier:** <https://bergscope.com/verify>  
**CLI:** `python -m pip install iceberg-ledger-inspector && iceberg-ledger --demo`  
**Benchmark method and limitations:** [BENCHMARKS.md](https://github.com/lakhyach/bergscope/blob/main/BENCHMARKS.md)

The figures below describe the reproducible synthetic MinIO fixture only: **15,007 object versions, 9,504 seeded leaks caught, 0 false positives, 0 false negatives, and 0.3695 s median reconciliation across five runs.** They are not customer production results.

## Hacker News — Show HN

**Title:** Show HN: Bergscope — inspect Iceberg storage leaks and deletion evidence

**Body:**

Iceberg metadata describes which files a table references, while object storage can retain orphaned current and noncurrent versions after snapshot expiration or a failed purge. Bergscope is a read-only inspector that reconstructs the metadata graph, reconciles it with an S3-compatible version inventory, and creates signed, replayable findings without reading table rows or deleting objects.

The no-credential sandbox and a sample signed report are live at https://bergscope.com. In our reproducible local MinIO fixture, the scanner examined 15,007 simulated object versions (including delete markers), detected 9,504 seeded leaks, had 0 false positives and 0 false negatives, and recorded a 0.3695 s median reconciliation time across five runs. These are fixture measurements, not customer results; setup and limitations are documented in the benchmark.

Try the CLI demo with `python -m pip install iceberg-ledger-inspector && iceberg-ledger --demo`. I’m looking for Iceberg platform engineers to challenge the reconciliation model and identify metadata or versioning cases we should cover.

## Reddit — r/dataengineering

**Title:** I built a read-only Iceberg/S3 leak inspector; looking for feedback on the reconciliation model

**Body:**

I built Bergscope to answer a narrow operational question: after an Iceberg cleanup, are there still unreferenced or noncurrent object versions in the bucket? It compares Iceberg metadata reachability with an S3-compatible version inventory and exports signed findings. It does not read table rows or delete objects.

There’s a no-login synthetic sandbox and sample report at https://bergscope.com. The local MinIO fixture measured 15,007 object versions, 9,504 seeded leaks caught, zero false positives/negatives, and 0.3695 s median reconciliation over five runs. This is synthetic benchmark data, not a customer result. I’d especially value feedback from people who have investigated failed purges or versioning retention. CLI demo: `python -m pip install iceberg-ledger-inspector && iceberg-ledger --demo`.

## X / LinkedIn

Iceberg cleanup can succeed while old object versions remain. Bergscope compares Iceberg metadata reachability with S3-compatible version listings, then produces signed, replayable evidence—without reading table rows or deleting objects.

Try the synthetic sandbox: https://bergscope.com

Benchmark (local MinIO fixture): 15,007 object versions; 9,504 seeded leaks caught; 0 FP/FN; 0.3695 s median across five runs. Fixture result, not customer production data. `pip install iceberg-ledger-inspector && iceberg-ledger --demo`

## Five individual design-partner outreach templates

Personalize the bracketed sentence from a relevant public signal. Send one-to-one; do not bulk-send. Ask before receiving any customer bundle.

### 1. Iceberg platform lead

**Subject:** How do you verify Iceberg purge results at [Company]?

Hi [Name] — I saw your [specific Iceberg/catalog/platform work]. I’m building Bergscope, a read-only tool that traces Iceberg metadata references and compares them with object versions after cleanup. Would you be open to a 20-minute review of the evidence model against one synthetic or metadata-only case? The sandbox is at https://bergscope.com.

### 2. Data lake / storage operations

**Subject:** A bounded review of orphaned Iceberg storage

Hi [Name] — your public note about [specific S3/lakehouse/storage signal] caught my eye. Bergscope estimates unreachable Iceberg storage by reconciling metadata with current and noncurrent object versions. If this is a recurring investigation for your team, could I learn how you identify and validate the current workaround? No production access is needed for the initial walkthrough: https://bergscope.com/#sandbox.

### 3. FinOps / cloud cost owner

**Subject:** Measuring Iceberg storage left behind after maintenance

Hi [Name] — I noticed [specific cost or lakehouse signal]. I’m testing whether teams can quantify object versions left behind after snapshot expiration or table cleanup. Bergscope produces a read-only, prefix-scoped estimate and signed findings; it does not delete anything. Would a short discovery call be useful to compare that workflow with your current process?

### 4. Privacy / retention owner

**Subject:** Evidence for bounded Iceberg deletion checks

Hi [Name] — I saw your work on [specific retention/privacy/audit signal]. Bergscope checks whether a bounded target remains reachable from active Iceberg metadata and whether matching object versions are still observable, then records the limits of the conclusion. Would you be willing to tell me what evidence your auditors require after a deletion request? Sample report: https://bergscope.com/reports/polaris.

### 5. Data reliability / governance lead

**Subject:** Reviewing storage drift across Iceberg catalogs

Hi [Name] — your [specific catalog/reliability signal] suggests you work close to this problem. Bergscope is an early read-only inspector for Iceberg metadata and S3-compatible version drift, with replayable signed workpapers. I’m looking for a small number of design partners to challenge coverage and permission boundaries before broader release. Would you have 20 minutes for a technical walkthrough?

**Follow-up once, after 5–7 business days:**

Hi [Name] — following up once in case this is relevant. If orphaned Iceberg storage or deletion evidence is not a current concern, no reply is needed. The public synthetic example is at https://bergscope.com; I’m happy to close the loop here.
