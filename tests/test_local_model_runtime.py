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
    assert local_model._ollama_timeout_seconds() == 45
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
    assert observed["configured_timeout"] == 90
    assert "SKAZ_LOCAL_LLM_AVAILABLE" not in local_model.os.environ
    assert events[-1][0] == "local_model_timeout"
    assert events[-1][1]["retryable"] is False
    assert events[-1][1]["disabled_until_restart"] is True



def test_local_model_output_sanitizer_removes_placeholders_but_keeps_life_event_marker():
    marker = '[[SKAZ_LIFE_EVENT {"story_id":"s","scene_id":"c","choice_id":"a"}]]'
    raw = (
        "Сказ: /think\nПод <Date> деревьями лежал ключ. "
        "[[SKAZ_SECRET hidden=true]] " + marker
    )
    result = local_model._sanitize_local_model_output(raw)
    assert result == "Под деревьями лежал ключ. " + marker
    assert "<Date>" not in result
    assert "SKAZ_SECRET" not in result


def test_local_model_response_applies_sanitizer_before_returning(monkeypatch):
    monkeypatch.delenv("SKAZ_LOCAL_PROVIDER", raising=False)
    monkeypatch.setenv("SKAZ_LOCAL_LLM_AVAILABLE", "1")
    marker = '[[SKAZ_LIFE_EVENT {"story_id":"s","scene_id":"c","choice_id":"a"}]]'
    captured = {}

    class FakeRuntime:
        def generate(self, system, prompt):
            return "Сказ: /think\nПод <Date> деревьями лежал ключ. " + marker

        def activeBackendName(self):
            return "fake-local"

    java_module = types.ModuleType("java")
    java_module.jclass = lambda name: (captured.update(class_name=name) or FakeRuntime())
    monkeypatch.setitem(sys.modules, "java", java_module)

    result = local_model.local_model_response(
        "system", "hello", available=lambda: True, call_lock=threading.Lock(),
        diagnostic=lambda *args, **kwargs: None,
        has_unexpected_script=lambda value: False,
    )

    assert result == "Под деревьями лежал ключ. " + marker
    assert captured["class_name"] == "com.skaz.manager.LocalModelRuntime"



def test_litert_timeout_keeps_model_enabled_for_recovery(monkeypatch):
    monkeypatch.setenv("SKAZ_LOCAL_PROVIDER", "litert")
    monkeypatch.setenv("SKAZ_LOCAL_LLM_AVAILABLE", "1")
    monkeypatch.setenv("SKAZ_LOCAL_MODEL_PATH", "/private/models/qwen.litertlm")
    monkeypatch.setenv("SKAZ_LOCAL_MODEL_TIMEOUT_SECONDS", "120")
    real_wait_for = asyncio.wait_for
    observed = {}
    events = []

    async def short_wait(coro, timeout):
        observed["configured_timeout"] = timeout
        return await real_wait_for(coro, timeout=0.01)

    monkeypatch.setattr(local_model.asyncio, "wait_for", short_wait)

    def slow_response(system, prompt):
        time.sleep(0.12)
        return "late"

    result = asyncio.run(local_model.local_model_response_async(
        "system", "hello", response_fn=slow_response,
        diagnostic=lambda name, **fields: events.append((name, fields)),
    ))
    assert result == ""
    assert observed["configured_timeout"] == 120
    assert local_model.os.environ.get("SKAZ_LOCAL_LLM_AVAILABLE") == "1"
    assert events[-1][1]["retryable"] is True
    assert events[-1][1]["disabled_until_restart"] is False


def test_litert_generation_error_reinitializes_engine_for_next_turn(monkeypatch, tmp_path):
    monkeypatch.setenv("SKAZ_LOCAL_PROVIDER", "litert")
    monkeypatch.setenv("SKAZ_LOCAL_LLM_AVAILABLE", "1")
    monkeypatch.setenv("SKAZ_LOCAL_MODEL_PATH", str(tmp_path / "model.litertlm"))
    events = []

    class FakeRuntime:
        def activeBackendName(self):
            return "GPU"

        def generate(self, system, prompt):
            raise RuntimeError("native generation failed")

        def initialize(self, path):
            events.append(("initialize", path))
            return "CPU"

    runtime = FakeRuntime()
    java_module = types.ModuleType("java")
    java_module.jclass = lambda name: runtime
    monkeypatch.setitem(sys.modules, "java", java_module)

    result = local_model.local_model_response(
        "system", "hello", available=lambda: True, call_lock=threading.Lock(),
        diagnostic=lambda name, **fields: events.append((name, fields)),
        has_unexpected_script=lambda value: False,
    )
    assert result == ""
    assert local_model.os.environ.get("SKAZ_LOCAL_LLM_AVAILABLE") == "1"
    assert any(item[0] == "initialize" for item in events)
    assert any(item[0] == "local_model_reinitialized" for item in events)


def test_local_prompt_compaction_keeps_recent_thread_and_current_turn():
    long_prefix = "СТАРЫЙ КАНОН " * 1200
    prompt = (
        long_prefix
        + "\\n\\nНЕДАВНИЙ РАЗГОВОР:\\nПользователь: мы говорили о часах.\\nСказ: я помню механизм. "
        + "\\n\\nПАМЯТЬ ОБ ЭТОМ СОБЕСЕДНИКЕ:\\nЛюбит старые механизмы. "
        + "\\n\\nСООБЩЕНИЕ (Деменция):\\nА если часы идут назад? "
        + "\\n\\nПРАВИЛО ДЛЯ ТЕКУЩЕГО ХОДА:\\nОтветь на продолжение."
    )
    compact = local_model.compact_local_user_prompt(prompt)
    assert len(compact) <= 9000
    assert "Пользователь: мы говорили о часах" in compact
    assert "А если часы идут назад?" in compact
    assert "Любит старые механизмы" in compact


def test_local_persona_compaction_preserves_substantial_voice_sections():
    persona = "ЛИЧНОСТЬ И ЛИЧНАЯ ЛЕТОПИСЬ СКАЗА:\\n## Характер и манера общения\\n" + ("Упрямый, наблюдательный кот. " * 35)
    voice = "РУКОВОДСТВО ПО ЖИВОЙ РЕЧИ И ПОСТРОЕНИЮ ФРАЗ:\\n## Словарь и интонация\\n" + ("Говори естественно, не повторяйся. " * 35)
    compact = local_model.build_local_model_system_prompt(persona + "\\n" + voice)
    assert len(compact) > 1200
    assert "Говори естественно, не повторяйся." in compact
    assert "Упрямый, наблюдательный кот." in compact
