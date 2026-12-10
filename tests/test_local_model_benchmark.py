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
