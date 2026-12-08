from conversation_memory import empty_continuity, format_continuity, merge_continuity, parse_continuity


def test_parse_continuity_requires_real_source_message_ids():
    parsed = parse_continuity({
        "open_threads": [
            {"text": "Вернуться к настройке памяти", "status": "open", "evidence_ids": ["12", "999"]},
            {"text": "Выдуманная тема", "status": "open", "evidence_ids": ["999"]},
        ],
        "commitments": [
            {"text": "Прислать тестовый архив", "status": "open", "evidence_ids": ["13"]},
        ],
    }, {"12", "13"})
    assert parsed["open_threads"] == [{
        "text": "Вернуться к настройке памяти", "status": "open", "evidence_ids": ["12"]
    }]
    assert parsed["commitments"][0]["evidence_ids"] == ["13"]
    assert parsed["preferences"] == []


def test_merge_preserves_old_open_loops_and_applies_explicit_resolution():
    previous = empty_continuity()
    previous["open_threads"] = [
        {"text": "Проверить работу памяти на телефоне", "status": "open", "evidence_ids": ["10"]},
        {"text": "Обсудить голос Сказа", "status": "open", "evidence_ids": ["11"]},
    ]
    incoming = empty_continuity()
    incoming["open_threads"] = [
        {"text": "Проверить работу памяти на телефоне", "status": "resolved", "evidence_ids": ["12"]},
    ]
    merged = merge_continuity(previous, incoming)
    assert merged["open_threads"][0]["status"] == "resolved"
    assert merged["open_threads"][0]["evidence_ids"] == ["10", "12"]
    assert merged["open_threads"][1]["status"] == "open"


def test_relevant_memory_surfaces_only_active_relevant_items():
    memory = empty_continuity()
    memory["open_threads"] = [
        {"text": "Проверить память на телефоне", "status": "open", "evidence_ids": ["1"]},
        {"text": "Старый вопрос про погоду", "status": "resolved", "evidence_ids": ["2"]},
    ]
    memory["commitments"] = [
        {"text": "Подготовить архив логов для проверки", "status": "open", "evidence_ids": ["3"]},
        {"text": "Отправить старый отчёт", "status": "completed", "evidence_ids": ["4"]},
    ]
    rendered = format_continuity(memory, "Как там память и архив логов?")
    assert "Проверить память на телефоне" in rendered
    assert "Подготовить архив логов для проверки" in rendered
    assert "Старый вопрос про погоду" not in rendered
    assert "Отправить старый отчёт" not in rendered


def test_important_personal_context_is_preserved_and_ranked_for_private_support():
    previous = empty_continuity()
    previous["important_context"] = [
        {"text": "Человеку тяжело после утраты близкого; помогает спокойный разговор без давления",
         "status": "confirmed", "evidence_ids": ["db:101"]},
        {"text": "Старая заметка, которую человек попросил считать неактуальной",
         "status": "superseded", "evidence_ids": ["db:102"]},
    ]
    parsed = parse_continuity(previous, {"db:101", "db:102"})
    merged = merge_continuity(empty_continuity(), parsed)
    rendered = format_continuity(merged, "Мне опять тяжело после утраты")
    assert "тяжело после утраты" in rendered
    assert "помогает спокойный разговор" in rendered
    assert "неактуальной" not in rendered



def test_malformed_model_status_values_are_downgraded_instead_of_crashing():
    malformed = {
        "open_threads": [
            {"text": "Сохранить незакрытую тему", "status": ["resolved"], "evidence_ids": ["1"]},
            {"text": "Сохранить ещё одну тему", "status": {"state": "open"}, "evidence_ids": ["2"]},
        ],
        "commitments": [
            {"text": "Вернуться к обещанию", "status": ["completed"], "evidence_ids": ["3"]},
        ],
    }
    parsed = parse_continuity(malformed, {"1", "2", "3"})
    assert [item["status"] for item in parsed["open_threads"]] == ["tentative", "tentative"]
    assert parsed["commitments"][0]["status"] == "tentative"

    merged = merge_continuity({}, malformed)
    assert [item["status"] for item in merged["open_threads"]] == ["tentative", "tentative"]
    rendered = format_continuity(malformed, "незакрытую тему обещанию")
    assert rendered == "Подходящих незавершённых тем или устойчивых предпочтений пока нет."



def test_short_followup_retrieves_the_open_thread_from_recent_context():
    from conversation_memory import build_continuity_query

    memory = empty_continuity()
    memory["open_threads"] = [
        {
            "text": "Продолжить настройку долговременной памяти Сказа",
            "status": "open",
            "evidence_ids": ["db:77"],
        }
    ]
    query = build_continuity_query(
        "А что там?",
        "Человек: Мы обсуждали долговременную память Сказа и восстановление после перезапуска.\\n"
        "Сказ: Я проверю, сохраняются ли незакрытые темы.",
    )

    rendered = format_continuity(memory, query)

    assert "Продолжить настройку долговременной памяти Сказа" in rendered


def test_continuity_query_keeps_current_message_and_bounds_context():
    from conversation_memory import build_continuity_query

    query = build_continuity_query("И чем закончилось?", "x" * 5000, context_limit=2000)

    assert query.endswith("И чем закончилось?")
    assert len(query) <= 2400
