class GatewayError(Exception):
    code = "upstream_error"
    message = "The provider could not complete the request."

    def __init__(self, provider: str = ""):
        super().__init__(f"{provider}: {self.message}" if provider else self.message)


class MissingCredentials(GatewayError):
    code = "missing_credentials"
    message = "Set the provider API key on the server to use LIVE mode."


class MalformedCredentials(GatewayError):
    code = "malformed_credentials"
    message = "The server API key has an invalid format."


class AuthenticationFailed(GatewayError):
    code = "authentication_failed"
    message = "The provider rejected the server API key or its permissions."


class RateLimited(GatewayError):
    code = "rate_limited"
    message = "The provider rate limit was reached. Try again later."


class ProviderTimeout(GatewayError):
    code = "timeout"
    message = "The provider exceeded the request timeout."


class ConnectionFailed(GatewayError):
    code = "connection_failed"
    message = "The gateway could not connect to the provider."


class UnsupportedModel(GatewayError):
    code = "unsupported_model"
    message = "The requested model is unavailable. Choose a model from the allowlist."


class InterruptedStream(GatewayError):
    code = "interrupted_stream"
    message = "The provider stream ended before completion could be verified."


class MissingUsage(InterruptedStream):
    code = "missing_usage"
    message = "The provider did not return complete usage. Final billing is unavailable."


class InvalidRequest(GatewayError):
    code = "invalid_request"
    message = "Enter a nonblank prompt (up to 8000 characters) and a temperature from 0 to 1."
