import asyncio
import json
from types import SimpleNamespace

from ai_gateway import ask_openrouter_locked
from openrouter_policy import FreeModelQuota


class FakeResponse:
    def __init__(self, status, payload, headers=None):
        self.status = status
        self._payload = payload
        self.headers = headers or {}

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    async def text(self):
        return json.dumps(self._payload)


class FakeSession:
    def __init__(self, response, calls):
        self.response = response
        self.calls = calls

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    def post(self, url, **kwargs):
        self.calls.append((url, kwargs))
        return self.response


def gateway_kwargs(calls, events, statuses, http_status=200):
    response = FakeResponse(http_status, {"choices": [{"message": {"content": "Готовый ответ"}}]})
    client = SimpleNamespace(
        ClientTimeout=lambda **kwargs: kwargs,
        ClientSession=lambda **kwargs: FakeSession(response, calls),
    )
    return {
        "api_key": "test-key",
        "model": "provider/model-a",
        "fallback_models": ["provider/model-b"],
        "free_model_quota": FreeModelQuota(),
        "diagnostic": lambda name, **kwargs: events.append((name, kwargs)),
        "logger": SimpleNamespace(warning=lambda *args: None, info=lambda *args: None),
        "runtime_status": lambda value: statuses.append(value),
        "is_free_model": lambda model: model.endswith(":free"),
        "is_daily_free_limit": lambda payload: False,
        "build_content": lambda prompt, images: prompt,
        "has_unexpected_script": lambda answer: False,
        "safe_provider_code": lambda value: str(value),
        "http_client": client,
    }


def test_gateway_sends_injected_configuration_and_returns_provider_text():
    calls = []
    events = []
    statuses = []
    kwargs = gateway_kwargs(calls, events, statuses)

    answer = asyncio.run(
        ask_openrouter_locked("system", "hello", deadline_seconds=3, **kwargs)
    )

    assert answer == "Готовый ответ"
    assert len(calls) == 1
    url, request = calls[0]
    assert url.endswith("/chat/completions")
    assert request["headers"]["Authorization"] == "Bearer test-key"
    assert request["json"]["model"] == "provider/model-a"
    assert request["json"]["messages"][1]["content"] == "hello"
    assert statuses == ["Сказ подключён к Telegram. Связь с ИИ работает."]
    assert events[-1][0] == "openrouter_success"


def test_gateway_auth_failure_does_not_try_other_models():
    calls = []
    events = []
    statuses = []
    kwargs = gateway_kwargs(calls, events, statuses, http_status=401)
    kwargs["http_client"].ClientSession = lambda **opts: FakeSession(
        FakeResponse(401, {"error": {"code": 401, "message": "invalid key"}}), calls
    )

    try:
        asyncio.run(ask_openrouter_locked("system", "hello", deadline_seconds=3, **kwargs))
    except RuntimeError as error:
        assert "OpenRouter" in str(error)
    else:
        raise AssertionError("authentication failure must not return a response")

    assert len(calls) == 1
    assert calls[0][1]["json"]["model"] == "provider/model-a"
    assert any(name == "openrouter_http_error" for name, _ in events)
    assert statuses == []
