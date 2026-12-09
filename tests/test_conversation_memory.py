from conversation_memory import empty_continuity, format_continuity, merge_continuity, parse_continuity


def test_parse_continuity_requires_real_source_message_ids():
    parsed = parse_continuity({
        "open_threads": [
            {"text": "Вернуться к настройке памяти", "status": "open", "source_kind": "direct_user", "evidence_ids": ["db:12", "db:999"]},
            {"text": "Выдуманная тема", "status": "open", "source_kind": "direct_user", "evidence_ids": ["db:999"]},
        ],
        "commitments": [
            {"text": "Прислать тестовый архив", "status": "open", "source_kind": "direct_user", "evidence_ids": ["db:13"]},
        ],
    }, {"db:12", "db:13"})
    assert parsed["open_threads"] == [{
        "text": "Вернуться к настройке памяти", "status": "open",
        "source_kind": "direct_user", "evidence_ids": ["db:12"]
    }]
    assert parsed["commitments"][0]["evidence_ids"] == ["db:13"]
    assert parsed["preferences"] == []


def test_merge_preserves_old_open_loops_and_applies_explicit_resolution():
    previous = empty_continuity()
    previous["open_threads"] = [
        {"text": "Проверить работу памяти на телефоне", "status": "open", "source_kind": "direct_user", "evidence_ids": ["db:10"]},
        {"text": "Обсудить голос Сказа", "status": "open", "source_kind": "direct_user", "evidence_ids": ["db:11"]},
    ]
    incoming = empty_continuity()
    incoming["open_threads"] = [
        {"text": "Проверить работу памяти на телефоне", "status": "resolved", "source_kind": "direct_user", "evidence_ids": ["db:12"]},
    ]
    merged = merge_continuity(previous, incoming)
    assert merged["open_threads"][0]["status"] == "resolved"
    assert merged["open_threads"][0]["evidence_ids"] == ["db:10", "db:12"]
    assert merged["open_threads"][1]["status"] == "open"


def test_relevant_memory_surfaces_only_active_relevant_items():
    memory = empty_continuity()
    memory["open_threads"] = [
        {"text": "Проверить память на телефоне", "status": "open", "source_kind": "direct_user", "evidence_ids": ["db:1"]},
        {"text": "Старый вопрос про погоду", "status": "resolved", "source_kind": "direct_user", "evidence_ids": ["db:2"]},
    ]
    memory["commitments"] = [
        {"text": "Подготовить архив логов для проверки", "status": "open", "source_kind": "direct_user", "evidence_ids": ["db:3"]},
        {"text": "Отправить старый отчёт", "status": "completed", "source_kind": "direct_user", "evidence_ids": ["db:4"]},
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
         "status": "confirmed", "source_kind": "direct_user", "evidence_ids": ["db:101"]},
        {"text": "Старая заметка, которую человек попросил считать неактуальной",
         "status": "superseded", "source_kind": "direct_user", "evidence_ids": ["db:102"]},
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
            "source_kind": "direct_user", "evidence_ids": ["db:77"],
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
    assert "\nИ чем закончилось?" in query
    assert len(query) <= 2400


def test_continuity_query_normalizes_whitespace_and_uses_real_newline():
    from conversation_memory import build_continuity_query

    query = build_continuity_query("  а\n   что там?  ", "Тема: память\nСказ: проверю")

    assert query == "Тема: память\nСказ: проверю\nа что там?"


def test_memory_provenance_separates_facts_promises_corrections_and_guesses():
    parsed = parse_continuity({
        "important_context": [
            {"text": "Человек предпочитает спокойный разговор", "status": "confirmed",
             "source_kind": "direct_user", "evidence_ids": ["db:10"]},
        ],
        "preferences": [
            {"text": "Возможно, человеку нравится сарказм", "status": "confirmed",
             "source_kind": "inference", "evidence_ids": ["db:11"]},
        ],
        "commitments": [
            {"text": "Сказ обещал вернуться с результатом", "status": "open",
             "source_kind": "skaz_reply", "evidence_ids": ["reply:12"]},
            {"text": "Человек обещал прислать файл", "status": "open",
             "source_kind": "direct_user", "evidence_ids": ["db:13"]},
        ],
        "corrections": [
            {"text": "Человек уточнил, что имел в виду другой проект", "status": "confirmed",
             "source_kind": "explicit_correction", "evidence_ids": ["db:14"]},
            {"text": "Сказу показалось, что человек передумал", "status": "confirmed",
             "source_kind": "inference", "evidence_ids": ["db:15"]},
        ],
    }, {"db:10", "db:11", "db:13", "db:14", "db:15", "reply:12"})

    assert parsed["important_context"][0]["status"] == "confirmed"
    assert parsed["preferences"][0]["status"] == "tentative"
    assert parsed["commitments"][0]["source_kind"] == "skaz_reply"
    assert parsed["commitments"][1]["source_kind"] == "direct_user"
    assert len(parsed["corrections"]) == 1
    assert parsed["corrections"][0]["source_kind"] == "explicit_correction"


def test_old_memory_without_provenance_is_downgraded_and_labelled():
    memory = empty_continuity()
    memory["preferences"] = [
        {"text": "Любит короткие ответы", "status": "confirmed", "evidence_ids": ["db:1"]}
    ]
    merged = merge_continuity({}, memory)
    assert merged["preferences"][0]["status"] == "tentative"
    assert merged["preferences"][0]["source_kind"] == "legacy_unclassified"

    rendered = format_continuity(merged, "короткие ответы")
    assert "не классифицирован" in rendered
    assert "не утверждай как факт" in rendered



def test_relevant_continuity_tolerates_malformed_provenance_types():
    memory = empty_continuity()
    memory["preferences"] = [
        {"text": "Предпочитает спокойный тон", "status": "confirmed",
         "source_kind": ["direct_user"], "evidence_ids": ["db:9"]}
    ]

    rendered = format_continuity(memory, "спокойный тон")

    assert "не классифицирован" in rendered
    assert "не утверждай как факт" in rendered



def test_vague_followup_keeps_the_newest_active_thread_when_no_words_overlap():
    memory = empty_continuity()
    memory["open_threads"] = [
        {"text": "Вернуться к настройке панели владельца", "status": "open",
         "source_kind": "direct_user", "evidence_ids": ["db:201"]},
        {"text": "Проверить, почему Сказ теряет нить разговора", "status": "open",
         "source_kind": "direct_user", "evidence_ids": ["db:202"]},
        {"text": "Старую завершённую задачу", "status": "resolved",
         "source_kind": "direct_user", "evidence_ids": ["db:203"]},
    ]

    rendered = format_continuity(memory, "Ну и?")

    assert "Проверить, почему Сказ теряет нить разговора" in rendered
    assert "Вернуться к настройке панели владельца" in rendered
    assert "Старую завершённую задачу" not in rendered


def test_vague_followup_does_not_promote_unconfirmed_inference_to_fact():
    memory = empty_continuity()
    memory["open_threads"] = [
        {"text": "Возможно, собеседник хочет сменить тему", "status": "tentative",
         "source_kind": "inference", "evidence_ids": ["db:204"]},
    ]

    rendered = format_continuity(memory, "И что?")

    assert "предположение, не факт" in rendered



def test_inference_cannot_downgrade_confirmed_memory_or_its_provenance():
    previous = empty_continuity()
    previous["preferences"] = [{
        "text": "Предпочитает обсуждать проект небольшими этапами",
        "status": "confirmed",
        "source_kind": "direct_user",
        "evidence_ids": ["db:10"],
    }]
    incoming = empty_continuity()
    incoming["preferences"] = [{
        "text": "Предпочитает обсуждать проект небольшими этапами",
        "status": "tentative",
        "source_kind": "inference",
        "evidence_ids": ["db:11"],
    }]

    merged = merge_continuity(previous, incoming)

    item = merged["preferences"][0]
    assert item["status"] == "confirmed"
    assert item["source_kind"] == "direct_user"
    assert item["evidence_ids"] == ["db:10", "db:11"]


def test_explicit_user_resolution_can_close_an_open_thread():
    previous = empty_continuity()
    previous["open_threads"] = [{
        "text": "Вернуться к проверке восстановления памяти после перезапуска",
        "status": "open",
        "source_kind": "direct_user",
        "evidence_ids": ["db:20"],
    }]
    incoming = empty_continuity()
    incoming["open_threads"] = [{
        "text": "Вернуться к проверке восстановления памяти после перезапуска",
        "status": "resolved",
        "source_kind": "direct_user",
        "evidence_ids": ["db:21"],
    }]

    merged = merge_continuity(previous, incoming)

    item = merged["open_threads"][0]
    assert item["status"] == "resolved"
    assert item["source_kind"] == "direct_user"
    assert item["evidence_ids"] == ["db:20", "db:21"]


def test_inferred_resolution_cannot_close_a_user_commitment():
    previous = empty_continuity()
    previous["commitments"] = [{
        "text": "Подготовить результаты проверки диалоговой памяти",
        "status": "open",
        "source_kind": "direct_user",
        "evidence_ids": ["db:30"],
    }]
    incoming = empty_continuity()
    incoming["commitments"] = [{
        "text": "Подготовить результаты проверки диалоговой памяти",
        "status": "completed",
        "source_kind": "inference",
        "evidence_ids": ["db:31"],
    }]

    merged = merge_continuity(previous, incoming)

    item = merged["commitments"][0]
    assert item["status"] == "open"
    assert item["source_kind"] == "direct_user"


def test_skaz_reply_can_update_only_its_own_trusted_commitment():
    previous = empty_continuity()
    previous["commitments"] = [{
        "text": "Сказ проверит восстановление памяти после перезапуска",
        "status": "open",
        "source_kind": "skaz_reply",
        "evidence_ids": ["reply:40"],
    }]
    incoming = empty_continuity()
    incoming["commitments"] = [{
        "text": "Сказ проверит восстановление памяти после перезапуска",
        "status": "completed",
        "source_kind": "skaz_reply",
        "evidence_ids": ["reply:41"],
    }]

    merged = merge_continuity(previous, incoming)

    assert merged["commitments"][0]["status"] == "completed"
    assert merged["commitments"][0]["evidence_ids"] == ["reply:40", "reply:41"]


def test_scoped_memories_keep_identical_text_separate_between_projects():
    previous = empty_continuity()
    previous["open_threads"] = [
        {"text": "Подготовить экран управления", "scope": "проект Сказ",
         "status": "open", "source_kind": "direct_user", "evidence_ids": ["db:301"]},
        {"text": "Подготовить экран управления", "scope": "проект Маяк",
         "status": "open", "source_kind": "direct_user", "evidence_ids": ["db:302"]},
    ]

    merged = merge_continuity({}, previous)

    assert len(merged["open_threads"]) == 2
    assert {item["scope"] for item in merged["open_threads"]} == {
        "проект Сказ", "проект Маяк"
    }


def test_relevant_continuity_filters_other_project_when_scope_is_named():
    memory = empty_continuity()
    memory["open_threads"] = [
        {"text": "Подготовить экран управления", "scope": "проект Сказ",
         "status": "open", "source_kind": "direct_user", "evidence_ids": ["db:311"]},
        {"text": "Подготовить экран управления", "scope": "проект Маяк",
         "status": "open", "source_kind": "direct_user", "evidence_ids": ["db:312"]},
    ]

    rendered = format_continuity(memory, "Продолжим проект Сказ: экран управления")

    assert "scope: проект Сказ" in rendered
    assert "scope: проект Маяк" not in rendered


def test_explicit_correction_is_prioritized_over_old_thread_in_same_project():
    memory = empty_continuity()
    memory["open_threads"] = [
        {"text": "Продолжить разработку проекта Сказ", "scope": "проект Сказ",
         "status": "open", "source_kind": "direct_user", "evidence_ids": ["db:321"]},
    ]
    memory["corrections"] = [
        {"text": "Поправка: речь шла о проекте Сказ, а не о проекте Маяк",
         "scope": "проект Сказ", "status": "confirmed",
         "source_kind": "explicit_correction", "evidence_ids": ["db:322"]},
    ]

    rendered = format_continuity(memory, "Вернёмся к проекту Сказ")

    assert rendered.index("corrections") < rendered.index("open_threads")
    assert "проекте Сказ, а не о проекте Маяк" in rendered


def test_parse_and_merge_preserve_optional_scope_without_changing_legacy_entries():
    parsed = parse_continuity({
        "open_threads": [
            {"text": "Проверить сборку", "scope": "проект Сказ",
             "status": "open", "source_kind": "direct_user", "evidence_ids": ["db:331"]},
            {"text": "Проверить архив", "status": "open",
             "source_kind": "direct_user", "evidence_ids": ["db:332"]},
        ]
    }, {"db:331", "db:332"})

    merged = merge_continuity({}, parsed)

    assert merged["open_threads"][0]["scope"] == "проект Сказ"
    assert "scope" not in merged["open_threads"][1]


def test_scoped_continuity_replay_keeps_project_context_across_short_followups():
    from conversation_memory import build_continuity_query

    memory = empty_continuity()
    memory["open_threads"] = [
        {"text": "Подготовить экран управления", "scope": "проект Сказ",
         "status": "open", "source_kind": "direct_user", "evidence_ids": ["db:401"]},
        {"text": "Подготовить экран управления", "scope": "проект Маяк",
         "status": "open", "source_kind": "direct_user", "evidence_ids": ["db:402"]},
    ]
    memory["corrections"] = [
        {"text": "Поправка: экран управления в проекте Сказ должен использовать общее ядро",
         "scope": "проект Сказ", "status": "confirmed",
         "source_kind": "explicit_correction", "evidence_ids": ["db:403"]},
    ]

    skaz_query = build_continuity_query(
        "А что дальше?",
        "Человек: Вернёмся к проекту Сказ. Экран управления должен использовать общее ядро.",
    )
    skaz_context = format_continuity(memory, skaz_query)

    assert "scope: проект Сказ" in skaz_context
    assert "scope: проект Маяк" not in skaz_context
    assert "Поправка: экран управления" in skaz_context
    assert skaz_context.index("corrections") < skaz_context.index("open_threads")

    mayak_query = build_continuity_query(
        "А что дальше?",
        "Человек: Теперь переключимся на проект Маяк. Там тоже нужен экран управления.",
    )
    mayak_context = format_continuity(memory, mayak_query)

    assert "scope: проект Маяк" in mayak_context
    assert "scope: проект Сказ" not in mayak_context
    assert "Поправка: экран управления" not in mayak_context

    # Without an explicit project in the recent conversation, both relevant
    # project threads remain available instead of guessing the intended scope.
    general_context = format_continuity(memory, "Как продвигается экран управления?")
    assert "scope: проект Сказ" in general_context
    assert "scope: проект Маяк" in general_context



def test_advice_lifecycle_requires_skaz_reply_to_offer_and_user_report_for_outcome():
    parsed = parse_continuity({
        "advice": [
            {"text": "Попробовать короткую прогулку", "status": "offered",
             "source_kind": "skaz_reply", "evidence_ids": ["reply:10"]},
            {"text": "Ложное предложение", "status": "offered",
             "source_kind": "direct_user", "evidence_ids": ["db:11"]},
            {"text": "Догадка, что совет помог", "status": "helpful",
             "source_kind": "inference", "evidence_ids": ["db:12"]},
            {"text": "Сказ сам решил, что совет опробован", "status": "tried",
             "source_kind": "skaz_reply", "evidence_ids": ["reply:13"]},
            {"text": "Человек попробовал прогулку", "status": "tried",
             "source_kind": "direct_user", "evidence_ids": ["db:14"]},
        ]
    }, {"reply:10", "db:11", "db:12", "reply:13", "db:14"})

    assert [item["status"] for item in parsed["advice"]] == [
        "offered", "tentative", "tentative", "tentative", "tried"
    ]
    assert parsed["advice"][0]["source_kind"] == "skaz_reply"
    assert parsed["advice"][-1]["source_kind"] == "direct_user"


def test_inference_cannot_claim_that_advice_was_tried_or_helpful():
    previous = empty_continuity()
    previous["advice"] = [{
        "text": "Попробовать короткую прогулку вечером",
        "status": "offered",
        "source_kind": "skaz_reply",
        "evidence_ids": ["reply:20"],
    }]
    guessed = parse_continuity({
        "advice": [{
            "text": "Попробовать короткую прогулку вечером",
            "status": "helpful",
            "source_kind": "inference",
            "evidence_ids": ["db:21"],
        }]
    }, {"db:21"})
    after_guess = merge_continuity(previous, guessed)
    assert after_guess["advice"][0]["status"] == "offered"
    assert after_guess["advice"][0]["source_kind"] == "skaz_reply"

    reported = parse_continuity({
        "advice": [{
            "text": "Попробовать короткую прогулку вечером",
            "status": "helpful",
            "source_kind": "direct_user",
            "evidence_ids": ["db:22"],
        }]
    }, {"db:22"})
    after_report = merge_continuity(after_guess, reported)
    assert after_report["advice"][0]["status"] == "helpful"
    assert after_report["advice"][0]["evidence_ids"] == ["reply:20", "db:21", "db:22"]


def test_advice_memory_is_relevant_to_followups_and_hides_superseded_items():
    memory = empty_continuity()
    memory["advice"] = [
        {"text": "Попробовать короткую прогулку вечером", "status": "offered",
         "source_kind": "skaz_reply", "evidence_ids": ["reply:31"]},
        {"text": "Дыхательная пауза помогла перед сложным разговором", "status": "helpful",
         "source_kind": "direct_user", "evidence_ids": ["db:32"]},
        {"text": "Старый совет, который человек попросил больше не использовать",
         "status": "superseded", "source_kind": "explicit_correction", "evidence_ids": ["db:33"]},
    ]

    relevant = format_continuity(memory, "Как сработал совет про прогулку?")
    assert "Попробовать короткую прогулку вечером" in relevant
    assert "Старый совет" not in relevant

    vague_followup = format_continuity(memory, "И помогло?")
    assert "Попробовать короткую прогулку вечером" in vague_followup



def test_replayed_advice_offer_cannot_overwrite_a_user_reported_outcome():
    previous = empty_continuity()
    previous["advice"] = [{
        "text": "Попробовать короткую прогулку вечером",
        "status": "helpful",
        "source_kind": "direct_user",
        "evidence_ids": ["reply:40", "db:41"],
    }]
    replayed_offer = parse_continuity({
        "advice": [{
            "text": "Попробовать короткую прогулку вечером",
            "status": "offered",
            "source_kind": "skaz_reply",
            "evidence_ids": ["reply:40"],
        }]
    }, {"reply:40"})
    merged = merge_continuity(previous, replayed_offer)
    assert merged["advice"][0]["status"] == "helpful"
    assert merged["advice"][0]["source_kind"] == "direct_user"

    invalid_offer = parse_continuity({
        "advice": [{
            "text": "Попробовать короткую прогулку вечером",
            "status": "offered",
            "source_kind": "direct_user",
            "evidence_ids": ["db:42"],
        }]
    }, {"db:42"})
    merged_again = merge_continuity(merged, invalid_offer)
    assert merged_again["advice"][0]["status"] == "helpful"
