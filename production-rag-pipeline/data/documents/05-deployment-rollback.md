# SYNTHETIC ENTERPRISE DOCUMENTATION — Fictional training material for a university assignment. Not real company documentation.

# Deployment and Rollback Procedures

This synthetic document defines deployment and rollback procedures on the
fictional Northwind Cloud Platform (NCP). All thresholds are invented.

## Progressive delivery: canary stages

Production services deploy through a canary pipeline with three stages:
5% of traffic for 10 minutes, then 25% for 15 minutes, then 100%. A stage
promotes only if all health gates pass at every evaluation window (evaluated
every 60 seconds): HTTP 5xx rate below 1% of requests, p95 latency within 20%
of the 7-day baseline, and Kubernetes readiness for all canary pods. If any
gate fails twice in a stage, the pipeline halts and routes to the rollback
decision in the next section. Deployments outside the change window
(weekdays 09:00–17:00 region local time) require canary stages of 5% then
100% and a second approver.

## Health gates and error budgets

Each service declares an error budget policy: 30-day availability SLO of
99.9% (43.2 minutes of allowed downtime per month for a continuously available
service). When more than 50% of the monthly error budget is consumed, the
pipeline automatically extends canary stages (5% for 30 minutes, 50% for 30
minutes) and blocks non-emergency deploys. A failed deployment that breaches
the 5xx gate returns `ERR-DEPLOY-207` (canary health gate failed) with the
failing metric, observed value, and threshold in the response body; on-call
does not need to scrape logs to learn which gate tripped.

## Rollback procedure

Rollback is a first-class pipeline action, not a manual redeploy. Triggering
rollback restores the previous artifact digest and configuration snapshot,
weighted back to 100% within 90 seconds for stateless services. Database
schema migrations follow the expand-and-contract pattern: migrations are
backward compatible for one release (expand), and destructive contract changes
ship in the following release, so rollback never requires a database downgrade.
If rollback itself fails health gates within 5 minutes, the incident is
declared SEV-2 by default (see the observability document) and automated
changes freeze for the service. Emergency rollback ("break glass") skips
approvals but pages the service owner and records a reason in the audit log.

## Verification after deployment

Post-deployment verification runs synthetic transactions against critical user
journeys (login, primary read path, primary write path) for 10 minutes after
full promotion. Failure of a synthetic journey after 100% promotion triggers
the same automatic rollback as a canary gate failure, even though traffic
already shifted. Configuration-only changes use the same pipeline with stages
of 25% and 100% because most production incidents on NCP historically came
from configuration, not code. Feature flags are preferred over redeploys for
behavior changes that may need reversal inside 1 hour.

## Common failure modes

`ERR-DEPLOY-207` usually means the canary was unhealthy, not that the deploy
mechanism failed; check the named gate before retrying. `ERR-DEPLOY-311`
(rollback blocked by schema contract) means a destructive migration already
ran — do not force the rollback; forward-fix instead. Flapping readiness
probes (pod ready/unready cycles under 30 seconds) usually indicate node
pressure; cordoning the node pool is preferable to restarting the deploy.
