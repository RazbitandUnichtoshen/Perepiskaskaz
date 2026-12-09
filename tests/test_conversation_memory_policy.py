from pathlib import Path

from conversation_memory import (
    GROUP_MEMORY_POLICY,
    PERSONAL_MEMORY_POLICY,
    format_continuity,
    merge_continuity,
    parse_continuity,
)


def test_explicit_health_context_is_valid_private_important_context():
    parsed = parse_continuity(
        {
            "important_context": [
                {
                    "text": "Человек сам рассказал о лечении тревожного расстройства и о том, какая поддержка ему помогает.",
                    "status": "confirmed",
                    "source_kind": "direct_user",
                    "evidence_ids": ["db:101"],
                }
            ]
        },
        {"db:101"},
    )

    assert len(parsed["important_context"]) == 1
    assert parsed["important_context"][0]["status"] == "confirmed"
    merged = merge_continuity({}, parsed)
    rendered = format_continuity(merged, "лечение тревожного расстройства")
    assert "лечении тревожного расстройства" in rendered


def test_private_health_policy_allows_explicit_facts_without_inference():
    policy = PERSONAL_MEMORY_POLICY.casefold()
    assert "психическом здоровье" in policy
    assert "диагнозах" in policy
    assert "сам поделился" in policy
    assert "не ставь диагнозов" in policy
    assert "только в private_context" in policy


def test_group_policy_explicitly_excludes_health_and_crisis_details():
    policy = GROUP_MEMORY_POLICY.casefold()
    assert "здоровье" in policy
    assert "психическом состоянии" in policy
    assert "кризисах" in policy
    assert "только в личной памяти" in policy


def test_runtime_prompts_use_the_canonical_memory_policies():
    source = (Path(__file__).resolve().parents[1] / "bot.py").read_text(encoding="utf-8")
    assert "PERSONAL_MEMORY_POLICY" in source
    assert "GROUP_MEMORY_POLICY" in source
    assert "Не сохраняй психиатрические, медицинские, травматические и кризисные подробности" not in source



def test_runtime_memory_prompt_tracks_advice_only_with_provenance_and_outcome_evidence():
    source = (Path(__file__).resolve().parents[1] / "bot.py").read_text(encoding="utf-8")
    assert "advice — отдельная личная категория" in source
    assert "source_kind skaz_reply" in source
    assert "status offered" in source
    assert "not_helpful" in source
    assert "никогда не угадывай" in source
    assert "никогда не переносятся в group_context" in source
    assert "РАНЕЕ ДАННЫЕ СОВЕТЫ" in source
    assert "helpful/not_helpful" in source
    assert "не требуй отчёта" in source
