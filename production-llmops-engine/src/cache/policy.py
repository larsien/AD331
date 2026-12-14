import re
from dataclasses import dataclass

# Full matches intentionally limit caching to the published, fixed operations catalog.
CATALOG = {
    "kubernetes:staging:access": (
        r"how (?:do|can) (?:i|we) (?:get |gain )?access (?:to )?"
        r"the staging kubernetes cluster",
        "Connect to the company VPN and authenticate through SSO. Request the staging "
        "developer role through the platform access portal, then select the staging Kubernetes context.",
    ),
    "kubernetes:production:access": (
        r"(?:what are the production access restrictions|how (?:do|can) (?:i|we) "
        r"(?:get |gain )?access (?:to )?the production kubernetes cluster)",
        "Production access requires an approved change or active incident, on-call approval, "
        "and time-limited credentials. Routine developer access is restricted.",
    ),
    "password:procedure": (
        r"what is the password reset procedure",
        "Open the SSO self-service portal and use Reset Password. If your recovery "
        "factor is unavailable, contact the service desk through the approved channel.",
    ),
    "incident:escalation": (
        r"what is the incident escalation procedure",
        "Page the on-call owner, declare severity, and record the incident in the "
        "incident channel. For critical incidents, assign an incident commander.",
    ),
    "deployment:procedure": (
        r"what is the deployment procedure",
        "Use the approved pipeline, deploy to staging first, verify smoke tests, "
        "then obtain approval before deploying to production. Record the rollback target.",
    ),
    "policy:public": (
        r"what are the internal operations policies",
        "Use least privilege, track changes in the approved system, keep secrets out of logs, "
        "and record deployment and incident decisions in the operations journal.",
    ),
}

SENSITIVE = re.compile(
    r"\b(?:api[_ -]?key|secret|confidential|ssn|bearer|access token)\b|"
    r"[\w.+-]+@[\w.-]+\.[a-z]{2,}|\b\d{3}-\d{2}-\d{4}\b|"
    r"\b(?:password|token)\s*[:=]", re.I,
)
PERSONAL = re.compile(r"\b(?:my|mine|our|specific user|tenant|customer)\b", re.I)
DYNAMIC = re.compile(r"\b(?:current|status|today|right now|timestamp|latest|random)\b", re.I)
DATABASE = re.compile(r"\b(?:database|sql|records?)\b", re.I)
CONVERSATION = re.compile(r"\b(?:previous|earlier|above|as discussed|last message)\b", re.I)


@dataclass(frozen=True)
class Decision:
    critical_key: str | None
    bypass_reason: str | None = None

    @property
    def can_write(self):
        return self.critical_key is not None

    @property
    def can_read(self):
        return self.can_write and self.bypass_reason is None


def assess(query: str, force_refresh: bool = False, tool: str | None = None) -> Decision:
    if SENSITIVE.search(query):
        return Decision(None, "sensitive_data")
    if tool:
        return Decision(None, "tool_dependent")
    for pattern, reason in (
        (PERSONAL, "personalized"), (DYNAMIC, "dynamic"), (DATABASE, "database_dependent"),
        (CONVERSATION, "conversation_dependent"),
    ):
        if pattern.search(query):
            return Decision(None, reason)
    normalized = query.strip().lower().removesuffix("?").strip()
    for key, (pattern, _) in CATALOG.items():
        if re.fullmatch(pattern, normalized, re.ASCII):
            return Decision(key, "force_refresh" if force_refresh else None)
    return Decision(None, "unknown_eligibility")
