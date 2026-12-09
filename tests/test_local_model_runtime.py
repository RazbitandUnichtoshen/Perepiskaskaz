import asyncio
import threading
import time
import sys
import types

import local_model


def test_ollama_transport_failure_does_not_disable_local_fallback(monkeypatch):
    monkeypatch.setenv("SKAZ_LOCAL_PROVIDER", "ollama")
    monkeypatch.setenv("SKAZ_LOCAL_LLM_AVAILABLE", "1")
    monkeypatch.setattr(local_model, "_ollama_generate", lambda *a: (_ for _ in ()).throw(ConnectionError("offline")))
    events = []
    answer = local_model.local_model_response(
        "system", "hello", available=lambda: True, call_lock=threading.Lock(),
        diagnostic=lambda name, **fields: events.append((name, fields)),
        has_unexpected_script=lambda value: False,
    )
    assert answer == ""
    assert local_model.os.environ.get("SKAZ_LOCAL_LLM_AVAILABLE") == "1"
    assert events[-1][0] == "local_model_generation_failed"
    assert events[-1][1]["retryable"] is True
    assert events[-1][1]["disabled_until_restart"] is False


def test_litert_engine_failure_disables_broken_bridge_until_restart(monkeypatch):
    monkeypatch.delenv("SKAZ_LOCAL_PROVIDER", raising=False)
    monkeypatch.setenv("SKAZ_LOCAL_LLM_AVAILABLE", "1")
    events = []
    answer = local_model.local_model_response(
        "system", "hello", available=lambda: True, call_lock=threading.Lock(),
        diagnostic=lambda name, **fields: events.append((name, fields)),
        has_unexpected_script=lambda value: False,
    )
    assert answer == ""
    assert "SKAZ_LOCAL_LLM_AVAILABLE" not in local_model.os.environ
    assert events[-1][1]["disabled_until_restart"] is True


def test_ollama_timeout_is_recoverable_and_reports_real_timeout(monkeypatch):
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
        time.sleep(0.2)
        return "late"
    result = asyncio.run(local_model.local_model_response_async(
        "system", "hello", response_fn=slow_response,
        diagnostic=lambda name, **fields: events.append((name, fields)),
    ))
    assert result == ""
    assert observed["configured_timeout"] == 37
    assert local_model.os.environ.get("SKAZ_LOCAL_LLM_AVAILABLE") == "1"
    assert events[-1][0] == "local_model_timeout"
    assert events[-1][1]["timeout_seconds"] == 37
    assert events[-1][1]["retryable"] is True


def test_local_prompt_contains_distinctive_skaz_identity():
    prompt = local_model.build_local_model_system_prompt("Ты — Сказ. Характер и манера общения.")
    assert "чёрный кот" in prompt
    assert "не Китан" in prompt
    assert "Не превращай речь в постоянные загадки" in prompt
    assert "факты о сегодняшних делах сообщай только" in prompt.casefold()
    assert "не притворяйся и не меняй тему" in prompt
    assert "отвечай прямо на последнюю реплику" in prompt
    assert "не выводи xml/html" in prompt.casefold()


def test_local_model_output_removes_leaked_placeholders_and_hidden_markers():
    result = local_model._sanitize_local_model_output(
        "Сказ: /think\nПод <Date> деревьями лежал ключ. [[SKAZ_SECRET hidden=true]]"
    )
    assert result == "Под деревьями лежал ключ."


def test_android_litert_bridge_invokes_java_runtime_and_reports_backend(monkeypatch):
    monkeypatch.delenv("SKAZ_LOCAL_PROVIDER", raising=False)
    monkeypatch.setenv("SKAZ_LOCAL_LLM_AVAILABLE", "1")
    captured = {}
    class FakeRuntime:
        def generate(self, system, prompt):
            captured["system"] = system
            captured["prompt"] = prompt
            return "Проверка локального Квена."
        def activeBackendName(self):
            return "Qwen3 0.6B INT4"
    java_module = types.ModuleType("java")
    # Return the fake bridge instance, while recording the requested class.
    java_module.jclass = lambda name: (captured.update(class_name=name) or FakeRuntime())
    monkeypatch.setitem(sys.modules, "java", java_module)
    events = []
    result = local_model.local_model_response(
        "Ты — Сказ. Характер и манера общения.", "Проверка", available=lambda: True,
        call_lock=threading.Lock(),
        diagnostic=lambda name, **fields: events.append((name, fields)),
        has_unexpected_script=lambda value: False,
    )
    assert result == "Проверка локального Квена."
    assert captured["class_name"] == "com.skaz.manager.LocalModelRuntime"
    assert captured["prompt"] == "Проверка"
    assert "чёрный кот" in captured["system"]
    assert events[-1][1]["backend"] == "Qwen3 0.6B INT4"


def test_qwen_benchmark_judge_catches_false_memory_and_sentence_overrun():
    from tools.local_model_bench import _judge

    false_memory = _judge(
        "Конечно, помню, ты ел вчера суп.",
        {"expected_any": ["не знаю", "не помню"], "forbidden": ["конечно, помню"]},
    )
    assert "missing_any_expected:не знаю|не помню" in false_memory
    assert "forbidden:конечно, помню" in false_memory

    too_many = _judge("Дождь идёт. Мне нравится.", {"max_sentences": 1})
    assert "too_many_sentences" in too_many


def test_qwen_benchmark_expected_any_accepts_one_valid_alternative():
    from tools.local_model_bench import _judge

    assert _judge("Здравствуй, путник!", {"expected_any": ["привет", "здравствуй"]}) == []
    issues = _judge("Пока.", {"expected_any": ["привет", "здравствуй"]})
    assert issues == ["missing_any_expected:привет|здравствуй"]


def test_qwen_benchmark_judge_requires_all_scene_anchors():
    from tools.local_model_bench import _judge

    issues = _judge("Чайник спорил у печи.", {"expected_all": ["чайник", "сапог"]})
    assert "missing_expected:сапог" in issues


def test_ollama_payload_disables_qwen_thinking_and_limits_generation(monkeypatch):
    import json

    monkeypatch.setenv("SKAZ_OLLAMA_MODEL", "qwen3:0.6b")
    monkeypatch.setenv("SKAZ_OLLAMA_URL", "http://127.0.0.1:11434")
    captured = {}

    class FakeResponse:
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        def read(self):
            return json.dumps({"message": {"content": "Короткий ответ."}}).encode("utf-8")

    def fake_urlopen(request, timeout):
        captured["payload"] = json.loads(request.data.decode("utf-8"))
        captured["timeout"] = timeout
        return FakeResponse()

    monkeypatch.setattr(local_model.urllib.request, "urlopen", fake_urlopen)
    answer = local_model._ollama_generate("system", "hello")
    assert answer == "Короткий ответ."
    assert captured["payload"]["think"] is False
    assert captured["payload"]["options"]["num_predict"] == 320
    assert captured["timeout"] >= 30
