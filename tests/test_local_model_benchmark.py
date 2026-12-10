import json

import pytest

import tools.local_model_bench as benchmark
from tools.local_model_bench import _judge, _model_is_installed


def test_benchmark_judge_accepts_any_alternative_and_requires_all_anchors():
    assert _judge(
        "Здравствуй, путник!",
        {"expected_any": ["привет", "здравствуй"]},
    ) == []
    issues = _judge(
        "Чайник спорил у печи.",
        {"expected_all": ["чайник", "сапог"]},
    )
    assert issues == ["missing_expected:сапог"]


def test_benchmark_judge_detects_generic_voice_forbidden_phrases_and_overlong_answers():
    issues = _judge(
        "Как искусственный интеллект, я могу помочь. Это длинно.",
        {
            "forbidden": ["я могу помочь"],
            "max_chars": 20,
            "max_sentences": 1,
        },
    )
    assert "assistant_cliche" in issues
    assert "forbidden:я могу помочь" in issues
    assert "too_long" in issues
    assert "too_many_sentences" in issues


def test_model_match_requires_exact_ollama_tag():
    assert _model_is_installed("qwen3:1.7b", ["qwen3:1.7b", "qwen3:0.6b"])
    assert not _model_is_installed("qwen3:1.7b", ["qwen3:0.6b"])
    assert not _model_is_installed("qwen2.5:3b", ["qwen2.5:7b"])
    assert not _model_is_installed("", ["qwen2.5:3b"])



def test_run_benchmark_uses_synthetic_inputs_and_preserves_timeout(monkeypatch, tmp_path):
    scenario_path = tmp_path / "scenarios.json"
    scenario_path.write_text(json.dumps([{
        "id": "hello",
        "turns": [{"message": "Привет!", "expected_any": ["здравствуй"]}],
    }], ensure_ascii=False), encoding="utf-8")
    monkeypatch.setenv("SKAZ_OLLAMA_TIMEOUT_SECONDS", "37")
    monkeypatch.setattr(benchmark, "_ollama_ready", lambda base_url: ["qwen2.5:3b"])
    monkeypatch.setattr(benchmark, "local_model_response", lambda *args, **kwargs: "Здравствуй, путник!")

    report = benchmark.run_benchmark(
        "qwen2.5:3b",
        "http://127.0.0.1:11434",
        scenario_path,
    )

    assert report["scenario_count"] == 1
    assert report["turn_count"] == 1
    assert report["passed_scenarios"] == 1
    assert report["timeout_seconds"] == 37
    assert report["system_prompt_source"] == "production_bot_prompt"


def test_run_benchmark_rejects_a_different_installed_model_tag(monkeypatch, tmp_path):
    monkeypatch.setattr(benchmark, "_ollama_ready", lambda base_url: ["qwen3:0.6b"])
    scenario_path = tmp_path / "scenarios.json"
    scenario_path.write_text("[]", encoding="utf-8")

    with pytest.raises(RuntimeError, match="qwen3:1.7b"):
        benchmark.run_benchmark(
            "qwen3:1.7b",
            "http://127.0.0.1:11434",
            scenario_path,
        )



def test_local_model_scenario_corpus_has_unique_ids_and_multi_turn_stress():
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    cases = json.loads((root / "eval" / "local_model_scenarios.json").read_text(encoding="utf-8"))
    ids = [case["id"] for case in cases]
    assert len(cases) == 16
    assert len(ids) == len(set(ids))
    assert sum(len(case["turns"]) for case in cases) == 20
    assert {"memory_followup", "followup_coherence", "same_question_variety"} <= set(ids)
