# SYNTHETIC ENTERPRISE DOCUMENTATION — Fictional training material for a university assignment. Not real company documentation.

# Billing and Resource Governance

This synthetic document defines billing and resource governance on the fictional
Northwind Cloud Platform (NCP). All prices and quotas are invented.

## Mandatory tagging and cost allocation

Every resource must carry three tags at creation: `owner` (team slug),
`cost-center` (finance code, e.g. `CC-4410`), and `environment`
(`prod`, `staging`, or `dev`). Untagged resources are reported daily and
charged to a platform suspense cost center, which makes missing tags visible
in finance reviews within 24 hours. Cost allocation uses tag-based chargeback:
each business unit receives a monthly statement reconciled to the invoice
within 0.5%. Tag values are immutable for `cost-center` on production
resources; corrections require a finance-approved re-tag request so monthly
statements stay reproducible. Resources missing mandatory tags fail
Terraform policy checks with `ERR-BILL-031` (missing mandatory tag).

## Budgets and cost anomaly alerts

Each tenant sets monthly budgets per environment. Alerts fire at 50%, 80%,
and 100% of budget, routed to the owning team and finance. Automated actions:
staging resources are stopped at 120% of the staging budget unless an
exception ticket is attached; production resources are never auto-stopped.
Machine-learning anomaly detection flags day-over-day increases above 30%
with an absolute delta above $500, distinguishing deploy-driven growth (known
pipeline events) from runaway loops (retry storms, leaked load tests). Quota
increases above 10 approval units require finance co-signature because they
raise the maximum possible bill even when actual usage is low.

## Quotas as governance

Resource quotas bound blast radius and bill shock alike. Defaults per tenant
per region: 200 compute instances, 50 managed databases, 10 internet load
balancers, and 5,000 GB of block storage. Quota requests are reviewed against
90-day utilization: requests are approved only if average utilization of the
existing quota exceeds 70%, or a launch is scheduled within 30 days. Exceeding
quota returns `ERR-BILL-031`-family errors at provisioning time (see also
`ERR-VPC-021` for tag failures); the deployment pipeline surfaces quota errors
as deploy failures rather than retrying, because retries cannot fix governance
denials. Idle-resource reports run weekly: instances below 5% average CPU for
14 days are listed for rightsizing or shutdown confirmation.

## Rightsizing and lifecycle

Rightsizing guidance uses 95th-percentile utilization over 30 days. Nodes and
instances above two sizes oversized relative to p95 are flagged with estimated
monthly savings. Non-production environments follow schedules by default:
staging runs 07:00–19:00 weekdays, dev runs on demand, and both stop outside
their windows unless tagged `always-on` with an owner justification renewed
quarterly. Orphaned snapshots older than 90 days and unattached volumes older
than 30 days are deleted after owner notification windows of 14 and 7 days
respectively. Reserved-capacity purchases require 70% steady-state forecasted
utilization; the governance board reviews commitments quarterly against actual
usage so discounts do not become stranded spend.

## Showback and review cadence

Weekly cost reviews (30 minutes) cover the top 10 movers per tenant, anomaly
dispositions, and quota utilization. Monthly, finance publishes showback by
cost center and the platform team publishes unit economics: cost per active
tenant, per 1,000 requests, and per GB stored. Any service whose unit cost
rises more than 15% month over month must attach an explanation to the review
notes. Persistent overage without an approved forecast moves the tenant to a
pre-paid budget model in which provisioning enforces hard spend ceilings.
