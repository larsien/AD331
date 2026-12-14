import httpx
import pytest

from gateway.app import app
from gateway.errors import (
    AuthenticationFailed, ConnectionFailed, MalformedCredentials, MissingCredentials,
    ProviderTimeout, RateLimited, UnsupportedModel,
)
from test_gateway import CLAUDE, GPT, Wire, gateway_for, response_for


@pytest.mark.parametrize("model", [GPT, CLAUDE])
@pytest.mark.parametrize(("status", "error"), [(401, AuthenticationFailed), (403, AuthenticationFailed),
                                               (429, RateLimited), (404, UnsupportedModel)])
async def test_typed_sdk_status_errors_are_redacted(model, status, error, caplog):
    fake_secret = "fixture-secret-do-not-echo"

    async def handler(request):
        return httpx.Response(status, json={"error": {"message": f"Authorization: Bearer {fake_secret}"}})

    async with gateway_for(handler) as gateway:
        with pytest.raises(error) as raised:
            _ = [chunk async for chunk in gateway.stream("hello", model)]
    rendered = str(raised.value)
    assert ("OpenAI" if model == GPT else "Anthropic") in rendered
    assert len(rendered) > 25
    assert fake_secret not in rendered + caplog.text
    assert raised.value.__suppress_context__


@pytest.mark.parametrize(("failure", "expected"), [(httpx.ReadTimeout, ProviderTimeout),
                                                   (httpx.ConnectError, ConnectionFailed)])
async def test_network_errors(failure, expected):
    async def handler(_):
        raise failure("fixture private diagnostic")

    async with gateway_for(handler) as gateway:
        with pytest.raises(expected) as raised:
            _ = [chunk async for chunk in gateway.stream("hello", GPT)]
        assert "fixture private diagnostic" not in str(raised.value)


async def test_request_deadline_closes_stream():
    wire = Wire([], pause=True)
    async with gateway_for(lambda _: response_for(wire), timeout=0.025) as gateway:
        with pytest.raises(ProviderTimeout):
            _ = [chunk async for chunk in gateway.stream("hello", GPT)]
    assert wire.closed.is_set()


@pytest.mark.parametrize(("model", "key_name"), [(GPT, "OPENAI_API_KEY"), (CLAUDE, "ANTHROPIC_API_KEY")])
@pytest.mark.parametrize(("key", "error"), [("", MissingCredentials), ("x-private-invalid", MalformedCredentials)])
async def test_lifespan_checks_credentials_and_returns_safe_sse_error(model, key_name, key, error, monkeypatch):
    monkeypatch.setenv("GATEWAY_MODE", "LIVE")
    monkeypatch.setenv(key_name, key)
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as http:
            config = await http.get("/api/models")
            html = await http.get("/")
            result = await http.post("/api/stream", json={"prompt": "hello", "model": model})
        with pytest.raises(error):
            _ = [c async for c in app.state.gateway.stream("hello", model)]
    assert result.status_code == 200 and "event: error" in result.text
    assert error.code in result.text and "event: final" not in result.text
    assert "OPENAI_API_KEY" not in config.text + html.text + result.text
    assert "x-private-invalid" not in config.text + html.text + result.text


@pytest.mark.parametrize("invalid", [
    {"prompt": " "}, {"prompt": "x" * 8001}, {"temperature": 1.01}, {"temperature": -0.01},
    {"temperature": "secret-token"}, {"api_key": "secret-token"},
])
async def test_sanitized_request_validation(invalid):
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as http:
        response = await http.post("/api/stream", json={"model": GPT, "prompt": "hi", **invalid})
    assert response.status_code == 422
    assert response.json()["code"] == "invalid_request"
    assert "secret-token" not in response.text


async def test_unknown_model_does_not_echo_untrusted_model(monkeypatch):
    monkeypatch.setenv("GATEWAY_MODE", "MOCK")
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as http:
            response = await http.post("/api/stream", json={"model": "bad-secret", "prompt": "hi"})
    assert "unsupported_model" in response.text
    assert "bad-secret" not in response.text


async def test_lifespan_owns_and_closes_clients(monkeypatch):
    monkeypatch.setenv("GATEWAY_MODE", "MOCK")
    async with app.router.lifespan_context(app):
        clients = app.state.gateway.clients
        assert len(clients) == 2
        assert all(not client.is_closed() for client in clients.values())
    assert all(client.is_closed() for client in clients.values())
