# SYNTHETIC ENTERPRISE DOCUMENTATION — Fictional training material for a university assignment. Not real company documentation.

# Observability and Incident Response

This synthetic document defines observability standards and incident response
on the fictional Northwind Cloud Platform (NCP). All values are invented.

## Signals: metrics, logs, traces

Every production service emits four signal classes. Metrics: RED metrics
(request rate, errors, duration) per endpoint plus saturation metrics (CPU,
memory, queue depth). Logs: structured JSON to stdout, retained 30 days hot
and 13 months cold, with mandatory fields `timestamp`, `level`, `service`,
`trace_id`, and `version`. Traces: OpenTelemetry spans propagated across
service boundaries, sampled at 10% baseline and 100% for requests with
status >= 500. Log lines must never contain secrets, tokens, or full request
bodies; the logging library redacts fields matching `*token*`, `*secret*`,
`*password*`, and `Authorization`.

## SLOs and alert thresholds

User-facing services carry a 99.9% monthly availability SLO and p95 latency
objectives per endpoint (default 300 ms for read APIs). Error-budget burn
alerts fire at two speeds: fast burn (2% of monthly budget in 1 hour) pages
immediately; slow burn (5% in 6 hours) opens a ticket. Infrastructure alerts:
node CPU above 90% for 10 minutes, pod restarts above 5 in 10 minutes, and
etcd disk usage above 70% all page the platform on-call. The generic server
error response body uses code `ERR-503` with a `trace_id` field so users can
reference the exact failing request; clients must not parse human-readable
error text.

## Severity levels and response targets

SEV-1 (platform or multi-tenant outage): acknowledge in 5 minutes, mitigation
underway in 30 minutes, incident commander assigned within 15 minutes.
SEV-2 (single service degraded or failed rollback): acknowledge in 15 minutes,
mitigation in 2 hours. SEV-3 (minor degradation, workaround exists):
acknowledge in 4 business hours. SEV-4 (cosmetic or internal-only): next
business day. Severity is declared by the first responder and can only be
lowered by the incident commander. Customer communication starts at 30 minutes
for SEV-1 and 2 hours for SEV-2, then hourly until mitigation.

## Incident workflow

1. Detect and declare: open the incident channel, assign commander and
   communications lead. 2. Mitigate before root-causing: rollback, shed load,
   or fail over — in that preference order for deploy-related incidents.
3. Diagnose with traces: start from the `trace_id` in user reports, never
   from log grepping alone. 4. Verify recovery with synthetic transactions
   and 15 minutes of clean RED metrics. 5. Write the timeline within the
   incident ticket while memory is fresh; the blameless postmortem follows
   within 5 business days for SEV-1/SEV-2, with action items owned and dated.

## Dashboards and runbooks

Each service owns a golden dashboard (traffic, errors, latency, saturation)
and runbooks linked from every alert. Runbooks must include the exact query
that fired the alert, the top three mitigations in order, and the rollback
command. Alert rules without runbook links fail CI. Quarterly game-days
rehearse AZ evacuation and regional failover; findings feed the error-budget
policy in the deployment document rather than living in meeting notes.
