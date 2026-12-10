# Product Validation Brief

## What the product does

Payout Workpapers helps bookkeeping firms verify that Stripe payouts landed in the bank and were recorded correctly in QuickBooks Online. The bookkeeper uploads three exports, reviews unexplained differences, and sends the client or controller a read-only month-end report backed by the original rows.

## Proof of demand

- An accounting practitioner trying to tie one $4,850 deposit to 50 invoices wrote, “I'm still the one doing that by hand in a spreadsheet.” [r/Accounting payout discussion](https://www.reddit.com/r/Accounting/comments/1oriuup/venting_reconciling_my_stripe_payouts_bank/)
- A practitioner serving multiple small businesses wrote, “The monthly reconciliation process is painful” and described incompatible exports. Suggested workarounds included a spreadsheet bridge and Power BI. [r/Accounting multi-client discussion](https://www.reddit.com/r/Accounting/comments/1rfh0wn/how_are_you_handling_stripe_imports_into/)
- A builder-thread participant reported adopting Synder instead of continuing to reconcile by hand each month. Published offers such as Acodei from $12/month, ClearDeposits from $49/month, and Reconciler from $59 month-to-month show commercial demand for adjacent tooling. Reconciler already advertises read-only matching and multi-entity audit trails. The open question is whether a firm will pay for faster independent close review. [r/SaaS builder discussion](https://www.reddit.com/r/SaaS/comments/1pobpqd/i_was_losing_my_mind_manually_reconciling_stripe/) · [Acodei](https://www.acodei.com/pricing) · [ClearDeposits](https://cleardeposits.com/) · [Reconciler](https://reconciler.co/pricing)

## Who pays and why

The first buyer is a US bookkeeping practice owner or fractional controller with 5–25 Stripe/QuickBooks client entities. Firms can use saved staff time to absorb more closes and give reviewers a consistent evidence trail. Proposed launch pricing is in USD per month, with a 14-day trial for one active client entity. An active entity is a client for which the firm runs a close review in the billing period.

| Tier | Price | Active client entities | Example monthly labor value |
| --- | ---: | ---: | ---: |
| Solo | $49 | 2 | $105 across 2 entities |
| Firm | $149 | 10 | $420 across 8 entities |
| Practice | $399 | 30 | $1,050 across 20 entities |

Examples assume 45 minutes saved per client-month and $70/hour in loaded labor cost. At eight clients the Firm plan breaks even at roughly 16 minutes saved per client-month. The example leaves $271/month in net labor value before onboarding or support costs. These are test assumptions. Paid conversion, realized savings and service costs remain unknown.

## Distribution and search

Each approved close packet gives a reviewer or client a reason to open the product. An explicit invite, scoped access, expiry and revocation allow the firm to control that handoff. A separate indexable sample, interactive calculator and guides for Stripe clearing-account mismatches target high-intent searches. Sample pages use illustrative data. Go-to-market measurement follows sample-to-trial, first approved close, repeat close, and recipient-to-trial conversion. Search ranking and the referral rate remain to be measured.

## Technical moat and focused v1

1. **Import and validate three exports.** Accept Stripe itemized automatic payout reports, bank CSVs, and QuickBooks Online Stripe clearing-account detail. Use validated reusable column mappings, immutable provenance, idempotent ingestion, and integer cents. V1 supports USD and one Stripe account per client. Stripe documents automatic and manual payout reporting separately. [Stripe payout documentation](https://docs.stripe.com/reports/payout-reconciliation)
2. **Reconcile and review.** Reconstruct gross-to-net batches, tie payouts to bank and ledger rows, and flag missing, duplicated, conflicting, and period-boundary items. Require approval for ambiguity and offer exact source-row explanations plus reproducible replay against versioned rules. The durable advantage would come from accumulated mapping coverage and a privacy-safe regression corpus of settlement edge cases. Both take time and pilot feedback to build.
3. **Approve and share.** Give practice reviewers a portfolio close queue, record decisions and approvals, and generate revocable, redacted client packets. Use a Next.js App Router and TypeScript UI with SSE for job progress, Redis and BullMQ for durable background execution, a Python FastAPI reconciliation engine, PostgreSQL for tenant-scoped evidence and review history, and S3-compatible storage for encrypted uploads and artifacts.

## Biggest risks and how v1 addresses them

- **Incumbents already cover the underlying job.** Test the exact read-only reviewer handoff alongside existing sync tools. Require at least two of five qualified pilot firms to commit at $149 and at least three to reach a median saving of 45 minutes per client-month.
- **Incomplete exports, duplicate amounts and close cutoffs can create false matches.** Keep dollar arithmetic deterministic, preserve row lineage, require review of unresolved candidates, and block auto-confirmation rollout on any incorrect auto-confirmation in the labeled trial set.
- **Setup costs and sensitive files can stall adoption.** Offer a working sample immediately, accept exports without bank credentials, reuse reviewed mappings, and make the approved packet redacted and access-controlled. Track onboarding and review time in pilot comparisons.

## Recommendation

Proceed with Payout Workpapers as the first product. Candidate #2 is PostgreSQL restore-drill evidence, with customer-hosted restoration and verifiable recovery reports. See [RESEARCH_REPORT.md](RESEARCH_REPORT.md) for the scored comparison and source coverage, and [DECISIONS.md](DECISIONS.md) for the decision record.
