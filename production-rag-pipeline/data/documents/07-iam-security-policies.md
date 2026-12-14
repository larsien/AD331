# SYNTHETIC ENTERPRISE DOCUMENTATION — Fictional training material for a university assignment. Not real company documentation.

# IAM and Security Policies on the Northwind Cloud Platform

This synthetic document defines identity and access management rules on the
fictional Northwind Cloud Platform (NCP). All values are invented.

## Identities and principals

Human users authenticate through the corporate IdP (OIDC) with hardware-key
MFA for production access. Workloads use short-lived workload identities:
each Kubernetes service account receives a projected token valid for 3600
seconds (1 hour), rotated automatically; tokens longer than 3600 seconds are
rejected by the API with `ERR-IAM-006` (token lifetime exceeded). Static
access keys are denied for production by policy; their presence in a code
scan fails the pipeline. Principals are users, groups, roles, and workload
identities. Every principal belongs to exactly one tenant (account), and
cross-tenant role assumption requires the `breakglass` role and dual approval.

## Roles and least privilege

Baseline roles: `viewer` (read-only, all tenants the user belongs to),
`deployer` (may assume pipeline execution roles), `operator` (may restart and
scale services), `admin` (full control within one tenant, excluding IAM
changes), and `security-auditor` (read access to audit logs and policies, no
mutation rights anywhere). Policies are JSON documents attached to roles with
explicit `Effect`, `Action`, `Resource`, and `Condition` elements. Wildcard
actions (`*`) and wildcard resources are permitted only in the built-in
`breakglass` policy, which requires MFA, a ticket reference condition, and a
maximum session duration of 900 seconds.

## Session and credential lifetimes

Interactive sessions last at most 8 hours; production elevation (`admin`
assumption) lasts at most 1 hour, after which the role must be re-assumed with
fresh MFA. Workload tokens: 3600 seconds default, configurable down to 300
seconds, never above 3600. API keys for approved integrations expire after 90
days and rotate automatically with a 7-day overlap window. Dormant users
(no login in 45 days) are disabled automatically; dormant workload identities
fail authentication after 60 days without a call and must be re-registered by
their owner. Password-based local users do not exist on NCP production.

## Policy evaluation and guardrails

Evaluation is default-deny: an action is allowed only if an `Allow` statement
matches and no `Deny` statement matches. Explicit deny always wins, including
organization guardrails such as "deny egress to the internet from data-tier
principals" and "deny disabling DNS hostnames". Guardrail policies are managed
by the platform security team and cannot be modified by tenant admins —
attempts return `ERR-IAM-041` (guardrail protected). Policy changes are
versioned and simulated against the previous week of CloudTrail-style audit
events before activation; simulations that would broaden access require
security-team approval.

## Audit and review

Every authorization decision above `viewer` is logged with principal, action,
resource, decision, and policy version. Audit logs are retained for 13 months
in append-only storage. Access is recertified quarterly: managers attest to
their reports' roles, and unused permissions (granted but never exercised in
90 days) are auto-presented as removal candidates. Findings of excessive
privilege feed the billing/governance review because over-privileged service
accounts correlate strongly with the cost anomalies described in the billing
document.
