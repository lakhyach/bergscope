# Bergscope | Investor pitch narrative

## 1. Thesis

Iceberg adoption moves table lifecycle through open metadata and object stores. A retention job can report success while an older S3 version is still present. Data-platform leaders need independent evidence for deletion and a dollar value for orphaned storage. Bergscope gives them both from the same read-only scan.

## 2. Problem

The same team handles policy changes, lakehouse compute, and audit tickets. Iceberg references, manifest entries and S3 version state represent different layers. Comparing by hand means custom scripts and repeated reviews. Apache Polaris issue #4891 documents cleanup artifacts left in S3 after DROP TABLE PURGE. AWS documents noncurrent versions surviving current-version expiration. [Polaris issue](https://github.com/apache/polaris/issues/4891) · [AWS version semantics](https://docs.aws.amazon.com/AmazonS3/latest/userguide/lifecycle-expire-general-considerations.html)

## 3. Product

Start with the public sandbox or locally installed Inspector. Upload a metadata bundle for the first review. Monitor one live catalog scope with read-only access when procurement permits it. Deliver an exact-bytes estimate and a signed deletion report with version-level evidence and an inconclusive state.

## 4. Why now

Iceberg deployments are normalizing distinct compute, catalog and storage layers. Maintenance systems are adding managed cleanup. A verifier can reuse those systems, enter with metadata-only acquisition, and give governance an independent record. Ryft and LakeOps are credible overlaps, and their roadmap can compress this gap. [Ryft](https://www.ryft.io/blog/announcing-ryft-data-retention-compliance-enforcement-for-apache-iceberg) · [LakeOps](https://lakeops.dev/solutions/governance)

## 5. Technical moat

Provenance-backed reachability across retained snapshots and visible versions, labeled engine-specific replay cases, and deadlines and decisions recorded in each customer's rollout. A durable product must catch incomplete evidence without making a false proof. The CLI and synthetic benchmark let buyers reproduce the method. Known supported scope is Iceberg v1/v2, S3 API compatibility, and Glue as the cloud catalog adapter. Expansion requires adapters and reference test suites.

## 6. Initial customer and go-to-market

Head of Data Platform at a B2B data company with a repeat cleanup workflow and an S3-backed Iceberg estate. Technical community posts lead to the sandbox, local Inspector, private baseline audit, recurring monitor, then the paid workspace. Target five informed interviews, three labeled runs and two paid design-partner pilots at $299/month before broadening engineering. Test whether the independent evidence changes reviewer behavior in companies already using an optimizer.

## 7. Bottom-up market sizing

| Model | Assumed eligible accounts | Annual revenue per account | Illustrative ARR |
| --- | ---: | ---: | ---: |
| TAM, global companies with repeat open-table storage verification needs | 4,000 | $5,988 | $23,952,000 |
| SAM, English-language S3/Glue/Iceberg buyer with a qualifying recurring workflow | 800 | $5,988 | $4,790,400 |
| 24-month SOM, supported paid accounts | 20 | $5,988 | $119,760 |

Every account count is an **unsourced scenario assumption**, including the market filters. Counts need validation through a deduplicated ICP sample and confirmed usage. The annualized rate uses Platform monthly pricing of $499/month. The 24-month target assumes a solo operating capacity of 20 paid organizations. It is neither traction nor a probability-weighted forecast.

## 8. Business model

Design-partner pilot at $299/month for a bounded initial scope; Platform at $499/month; Enterprise from $1,499/month for larger monitored scope, onboarding and support. These are launch hypotheses, not validated willingness-to-pay. Example contribution is based on directly measured worker, storage, support and provider costs once available. Use the [editable model](unit_economics.py) to test purchaser economics, CAC recovery, and churn sensitivity. Spend on acquisition only after task value and conversion become repeatable.

## 9. Evidence today

Public issues and published adjacent tools demonstrate problem and existing spend. The repository contains a runnable product, fixtures and reproducible benchmarks. Benchmark values are synthetic workload measurements. Customer, revenue, retention and security certification fields are unavailable. No sales traction is claimed.

## 10. Execution and ask

Fund a milestone-based design-partner phase to validate recurring evidence demand, actual cost recovery, and time saved. Prioritize compatible ownership scoping, support economics and real deployment outcomes. The funding amount and runway depend on buyer evidence and actual operator spend. [12-month roadmap](ROADMAP.md)
