import asyncio
import sys
import threading
import time
import types

import local_model


def test_litert_bridge_failure_disables_broken_runtime_until_restart(monkeypatch):
    monkeypatch.delenv("SKAZ_LOCAL_PROVIDER", raising=False)
    monkeypatch.setenv("SKAZ_LOCAL_LLM_AVAILABLE", "1")
    java_module = types.ModuleType("java")
    java_module.jclass = lambda name: (_ for _ in ()).throw(RuntimeError("bridge closed"))
    monkeypatch.setitem(sys.modules, "java", java_module)
    events = []

    result = local_model.local_model_response(
        "system",
        "hello",
        available=lambda: True,
        call_lock=threading.Lock(),
        diagnostic=lambda name, **fields: events.append((name, fields)),
        has_unexpected_script=lambda value: False,
    )

    assert result == ""
    assert "SKAZ_LOCAL_LLM_AVAILABLE" not in local_model.os.environ
    assert events[-1][0] == "local_model_generation_failed"
    assert events[-1][1]["retryable"] is False
    assert events[-1][1]["disabled_until_restart"] is True


def test_ollama_timeout_is_recoverable_and_uses_configured_timeout(monkeypatch):
    monkeypatch.setenv("SKAZ_LOCAL_PROVIDER", "ollama")
    monkeypatch.setenv("SKAZ_LOCAL_LLM_AVAILABLE", "1")
    monkeypatch.setenv("SKAZ_OLLAMA_TIMEOUT_SECONDS", "37")
    real_wait_for = asyncio.wait_for
    observed = {}

    async def short_wait(coro, timeout):
        observed["configured_timeout"] = timeout
        return await real_wait_for(coro, timeout=0.01)

    monkeypatch.setattr(local_model.asyncio, "wait_for", short_wait)
    events = []

    def slow_response(system, prompt):
        time.sleep(0.12)
        return "late"

    result = asyncio.run(local_model.local_model_response_async(
        "system",
        "hello",
        response_fn=slow_response,
        diagnostic=lambda name, **fields: events.append((name, fields)),
    ))

    assert result == ""
    assert observed["configured_timeout"] == 37
    assert local_model.os.environ.get("SKAZ_LOCAL_LLM_AVAILABLE") == "1"
    assert events[-1][0] == "local_model_timeout"
    assert events[-1][1]["timeout_seconds"] == 37
    assert events[-1][1]["retryable"] is True
    assert events[-1][1]["disabled_until_restart"] is False


def test_ollama_timeout_setting_is_bounded_and_invalid_value_falls_back(monkeypatch):
    monkeypatch.setenv("SKAZ_OLLAMA_TIMEOUT_SECONDS", "not-a-number")
    assert local_model._ollama_timeout_seconds() == 120
    monkeypatch.setenv("SKAZ_OLLAMA_TIMEOUT_SECONDS", "1")
    assert local_model._ollama_timeout_seconds() == 10
    monkeypatch.setenv("SKAZ_OLLAMA_TIMEOUT_SECONDS", "9999")
    assert local_model._ollama_timeout_seconds() == 600



def test_litert_timeout_still_disables_broken_bridge_until_restart(monkeypatch):
    monkeypatch.delenv("SKAZ_LOCAL_PROVIDER", raising=False)
    monkeypatch.setenv("SKAZ_LOCAL_LLM_AVAILABLE", "1")
    real_wait_for = asyncio.wait_for
    observed = {}

    async def short_wait(coro, timeout):
        observed["configured_timeout"] = timeout
        return await real_wait_for(coro, timeout=0.01)

    monkeypatch.setattr(local_model.asyncio, "wait_for", short_wait)
    events = []

    def slow_response(system, prompt):
        time.sleep(0.12)
        return "late"

    result = asyncio.run(local_model.local_model_response_async(
        "system",
        "hello",
        response_fn=slow_response,
        diagnostic=lambda name, **fields: events.append((name, fields)),
    ))

    assert result == ""
    assert observed["configured_timeout"] == 18
    assert "SKAZ_LOCAL_LLM_AVAILABLE" not in local_model.os.environ
    assert events[-1][0] == "local_model_timeout"
    assert events[-1][1]["retryable"] is False
    assert events[-1][1]["disabled_until_restart"] is True
