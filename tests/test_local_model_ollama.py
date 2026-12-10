import json
import threading
import urllib.request

import local_model


class _Response:
    def __init__(self, value):
        self.value = value

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return json.dumps({"message": {"content": self.value}}).encode("utf-8")


def test_ollama_local_provider_uses_persona_and_reports_backend(monkeypatch):
    monkeypatch.setenv("SKAZ_LOCAL_PROVIDER", "ollama")
    monkeypatch.setenv("SKAZ_LOCAL_LLM_AVAILABLE", "1")
    monkeypatch.setenv("SKAZ_OLLAMA_MODEL", "qwen-test:3b")
    monkeypatch.setenv("SKAZ_OLLAMA_TIMEOUT_SECONDS", "37")
    captured = {}

    def fake_urlopen(request, timeout):
        captured["url"] = request.full_url
        captured["timeout"] = timeout
        captured["payload"] = json.loads(request.data.decode("utf-8"))
        return _Response("Ответ Сказа")

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    events = []
    result = local_model.local_model_response(
        "Системная роль Сказа",
        "Привет",
        available=lambda: True,
        call_lock=threading.Lock(),
        diagnostic=lambda event, **fields: events.append((event, fields)),
        has_unexpected_script=lambda value: False,
    )

    assert result == "Ответ Сказа"
    assert captured["url"] == "http://127.0.0.1:11434/api/chat"
    assert captured["payload"]["model"] == "qwen-test:3b"
    assert captured["timeout"] == 37
    assert captured["payload"]["messages"][-1]["content"] == "Привет"
    assert events[-1][0] == "local_model_success"
    assert events[-1][1]["backend"] == "ollama:qwen-test:3b"


def test_ollama_transport_failure_keeps_local_provider_recoverable(monkeypatch):
    monkeypatch.setenv("SKAZ_LOCAL_PROVIDER", "ollama")
    monkeypatch.setenv("SKAZ_LOCAL_LLM_AVAILABLE", "1")

    def fail(*args, **kwargs):
        raise OSError("offline")

    monkeypatch.setattr(urllib.request, "urlopen", fail)
    events = []
    result = local_model.local_model_response(
        "system",
        "prompt",
        available=lambda: True,
        call_lock=threading.Lock(),
        diagnostic=lambda event, **fields: events.append((event, fields)),
        has_unexpected_script=lambda value: False,
    )
    assert result == ""
    assert __import__("os").environ.get("SKAZ_LOCAL_LLM_AVAILABLE") == "1"
    assert events[-1][0] == "local_model_generation_failed"
    assert events[-1][1]["retryable"] is True
    assert events[-1][1]["disabled_until_restart"] is False
