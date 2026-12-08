import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bot


def test_relevant_lore_finds_canon_section(monkeypatch):
    monkeypatch.setattr(
        bot,
        "LORE_DOCS",
        [("CANON.md", "# Китан\n\nКитан носит меч Полслово и приходит в Кагалот.")],
    )
    result = bot.relevant_lore("Где Китан и что за меч Полслово?")
    assert "Полслово" in result
    assert "CANON.md" in result


def test_relevant_lore_splits_long_chapters(monkeypatch):
    long_text = "# Глава о Сквозниках\n\n" + ("Сквозники предлагают «терпимее» вместо свободы в Крае. " * 180)
    monkeypatch.setattr(bot, "LORE_DOCS", [("book.md", long_text)])
    result = bot.relevant_lore("Сквозник Оборот")
    assert "Сквозник" in result


def test_telegram_split_respects_limit_and_preserves_text():
    text = ("Первая часть.\n\n" + "длинное слово " * 500).strip()
    chunks = bot.split_telegram_message(text, limit=120)
    assert len(chunks) > 1
    assert all(0 < len(chunk) <= 120 for chunk in chunks)
    assert " ".join(chunks).split() == text.split()


def test_relevant_lore_normalizes_russian_endings(monkeypatch):
    monkeypatch.setattr(
        bot,
        "LORE_DOCS",
        [
            ("characters.md", "# Сквозник\n\nСквозники — руки Сквозного в Крае. Они предлагают «терпимее» вместо свободы."),
            ("other.md", "# Лавка\n\nНа прилавке лежат старые лампы."),
        ],
    )
    result = bot.relevant_lore("Что известно о Сквозников?")
    assert "предлагают «терпимее» вместо свободы" in result


def test_relevant_lore_ranks_specific_passage_above_generic_mentions(monkeypatch):
    monkeypatch.setattr(
        bot,
        "LORE_DOCS",
        [
            ("book.md", "# Общие заметки\n\nКитан идёт по дороге. "
             "Полслово лежит в ножнах."),
            ("other.md", "# Путешествие\n\nКитан снова идёт по дороге. "
             "Полслово упоминается в рассказе."),
            ("canon.md", "## Цена Полслова\n\nПолслово забирает родственное слово, "
             "пока его не скажет другой."),
        ],
    )
    result = bot.relevant_lore("Какая цена у Полслова?")
    assert result.index("Цена Полслова") < result.index("Путешествие")


def test_failed_analysis_does_not_immediately_retry(monkeypatch):
    class CompletedTask:
        def result(self):
            return False

    chat_id = -100500
    task = CompletedTask()
    bot.analysis_tasks[chat_id] = task
    scheduled = []
    monkeypatch.setattr(bot, "count_unanalysed", lambda _chat: bot.ANALYZE_EVERY)
    monkeypatch.setattr(bot, "schedule_analysis", lambda chat: scheduled.append(chat))

    bot._analysis_finished(chat_id, task)

    assert scheduled == []
    assert chat_id not in bot.analysis_tasks


def test_successful_analysis_reschedules_messages_that_arrived_late(monkeypatch):
    class CompletedTask:
        def result(self):
            return True

    chat_id = -100501
    task = CompletedTask()
    bot.analysis_tasks[chat_id] = task
    scheduled = []
    monkeypatch.setattr(bot, "count_unanalysed", lambda _chat: bot.ANALYZE_EVERY)
    monkeypatch.setattr(bot, "schedule_analysis", lambda chat: scheduled.append(chat))

    bot._analysis_finished(chat_id, task)

    assert scheduled == [chat_id]


def test_relevant_lore_finds_character_relationships(monkeypatch):
    relationship_index = (
        "# Карта связей и последовательности событий\n\n"
        "## Персонажи\n\n"
        "| Ильвен | эльф | Лесная Тень — сестра Ильвена; "
        "Полслово; Китан | Канон, Книга 3 |"
    )
    monkeypatch.setattr(
        bot, "LORE_DOCS",
        [
            ("08_RELATIONSHIPS_AND_TIMELINE.md", relationship_index),
            ("other.md", "# Путешествие\n\nКитан идёт по дороге."),
        ],
    )
    result = bot.relevant_lore("Кто сестра Ильвена?")
    assert "Лесная Тень — сестра Ильвена" in result


def test_relevant_lore_prefers_timeline_for_temporal_questions(monkeypatch):
    timeline = (
        "# Карта связей и последовательности событий\n\n"
        "## Хронология\n\nТри года Китана между разрывом и приходом "
        "в Кагалот остаются открытым вопросом."
    )
    monkeypatch.setattr(
        bot, "LORE_DOCS",
        [
            ("08_RELATIONSHIPS_AND_TIMELINE.md", timeline),
            ("book.md", "# Дорога\n\nКитан шёл по дороге и молчал."),
        ],
    )
    result = bot.relevant_lore("Что происходило с Китаном в те три года?")
    assert "остаются открытым вопросом" in result


def test_group_memory_parser_filters_unknown_evidence_and_limits_fields():
    raw = """{
      "events": [{"text": "Встреча в таверне", "participants": ["Аня"],
                  "status": "confirmed", "evidence_ids": ["10", "999"]}],
      "running_jokes": [{"text": "Старая шутка", "status": "joke"}],
      "shared_facts": [], "open_threads": []
    }"""
    result = bot.parse_group_memory(raw, {"10"})
    assert result["events"][0]["evidence_ids"] == ["10"]
    assert result["events"][0]["status"] == "confirmed"
    assert result["running_jokes"][0]["status"] == "joke"


def test_group_memory_parser_rejects_non_json():
    import pytest
    with pytest.raises(ValueError):
        bot.parse_group_memory("not json", set())


def test_cancel_analysis_stops_pending_worker():
    import asyncio

    async def scenario():
        chat_id = -100902
        started = asyncio.Event()

        async def worker():
            started.set()
            await asyncio.Future()

        task = asyncio.create_task(worker())
        bot.analysis_tasks[chat_id] = task
        await started.wait()
        await bot.cancel_analysis(chat_id)
        assert task.cancelled()
        bot.analysis_tasks.pop(chat_id, None)

    asyncio.run(scenario())


def test_message_content_accepts_text_and_media_caption():
    class Message:
        text = None
        caption = "  подпись к фотографии  "

    assert bot.message_content(Message()) == "подпись к фотографии"
    Message.text = " обычный текст "
    assert bot.message_content(Message()) == "обычный текст"


def test_bot_mention_requires_exact_username():
    assert bot.is_bot_mentioned("Эй, @TavernBot, ответь", "tavernbot")
    assert not bot.is_bot_mentioned("Эй, @tavernbot_extra", "tavernbot")
    assert not bot.is_bot_mentioned("tavernbot без собачки", "tavernbot")



def test_group_memory_parser_supports_all_categories_and_caps_at_30():
    categories = (
        "events", "running_jokes", "shared_facts", "open_threads",
        "participant_facts", "relationships", "preferences", "personal_context",
    )
    raw = {key: [{"text": f"{key} {i}", "status": "confirmed",
                  "participants": ["Участник"], "evidence_ids": ["5"]}
                 for i in range(35)] for key in categories}
    result = bot.parse_group_memory(__import__("json").dumps(raw), {"5"})
    assert set(result) == set(categories)
    assert all(len(result[key]) == 30 for key in categories)
    assert result["personal_context"][0]["evidence_ids"] == ["5"]



def test_message_content_keeps_media_markers_without_file_payloads():
    class Message:
        text = None
        caption = None
        photo = [object()]
        video = None
        voice = None
        audio = None
        document = None
        sticker = None
        animation = None
        video_note = None
        contact = None
        location = None
        poll = None
        dice = None

    assert bot.message_content(Message()) == "[photo]"
    Message.caption = "пейзаж у таверны"
    assert bot.message_content(Message()) == "[photo] пейзаж у таверны"



def test_build_message_filter_supports_text_and_media():
    message_filter = bot.build_message_filter()
    assert message_filter is not None


def test_load_lore_recursively_includes_all_nested_markdown(tmp_path, monkeypatch):
    lore = tmp_path / "lore"
    (lore / "books").mkdir(parents=True)
    (lore / "characters").mkdir()
    (lore / "CANON.md").write_text("# Канон", encoding="utf-8")
    (lore / "books" / "book.md").write_text("# Книга", encoding="utf-8")
    (lore / "characters" / "bren.md").write_text("# Брен", encoding="utf-8")
    monkeypatch.setattr(bot, "LORE_DIR", lore)

    docs = bot.load_lore()

    assert {name for name, _ in docs} == {
        "CANON.md", "books/book.md", "characters/bren.md"
    }


def test_relevant_lore_prioritizes_character_dossier_and_full_book_context(monkeypatch):
    monkeypatch.setattr(
        bot,
        "LORE_DOCS",
        [
            ("books/book1.md", "# Глава 4. Ухо и имя\n\nБрен принял Китана в гильдию."),
            ("characters/bren.md", "# Брен\n\nБрен — старший гильдии, наставник Китана."),
            ("other.md", "# Случайная заметка\n\nБрен упоминается в чужом рассказе без подробностей."),
        ],
    )
    result = bot.relevant_lore("Расскажи про Брена")
    assert result.index("characters/bren.md") < result.index("other.md")
    assert "books/book1.md" in result



def test_relevant_lore_prioritizes_exact_named_artifact_over_generic_blade_mentions(monkeypatch):
    monkeypatch.setattr(
        bot,
        "LORE_DOCS",
        [
            ("books/book4.md", "# Старая история о двух клинках\n\n"
             "Дослов — второй из пары с Полусловом. Он выкован из ответа, "
             "договаривает оборванное и найдётся не в виде клинка."),
            ("misc.md", "# Оружие\n\n" + ("В Кагалоте встречаются странные клинки. " * 30)),
            ("other.md", "# Дорога\n\nКлинок висел у путника на поясе."),
        ],
    )
    result = bot.relevant_lore("Слышал о странном клинке Дослов?")
    assert "Дослов — второй из пары с Полусловом" in result
    assert "найдётся не в виде клинка" in result


def test_load_lore_includes_the_five_canonical_book_manuscripts():
    documents = dict(bot.load_lore())
    expected_books = {
        "books/Книга-1-Оборот.md",
        "books/Книга-2-Обломки.md",
        "books/Книга-3-Другая-сторона.md",
        "books/Книга-4-Сны-которые-звали.md",
        "books/Книга-5-Лампы-Китана.md",
    }

    assert expected_books.issubset(documents)
    assert "Утром на третий день" in documents["books/Книга-1-Оборот.md"]
    assert "Лампы Китана" in documents["books/Книга-5-Лампы-Китана.md"]
