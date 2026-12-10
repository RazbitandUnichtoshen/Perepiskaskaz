import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bot
import storage


def test_persona_defines_user_confirmed_appearance_and_amulet():
    persona = bot.SKAZ_PERSONA.casefold()
    for fact in ("чёрный кот", "шесть лап", "два хвоста", "жёлтые глаза",
                 "украл амулет у сквозника", "кагалоте", "деменция",
                 "тёмный капюшон", "потёртый плащ"):
        assert fact in persona


def test_persona_keeps_bot_lore_separate_from_book_canon():
    persona = bot.SKAZ_PERSONA.casefold()
    assert "не является частью книжного канона" in persona
    assert "не утверждай, что амулет украден у сквозника в книгах" in persona
    assert "не редактируй их" in persona
    assert "telegram" not in persona


def test_system_prompt_includes_persona_without_replacing_canon_rules():
    prompt = bot.build_skaz_system_prompt()
    assert "ЛИЧНОСТЬ И ЛИЧНАЯ ЛЕТОПИСЬ СКАЗА" in prompt
    assert "CANON.md" in prompt
    assert "всех книг в lore/books/" in prompt
    assert "амулет" in prompt.lower()


def test_skaz_diary_is_persistent_and_separate(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DB", tmp_path / "skaz.db")
    storage.init_db()
    storage.set_memory_consent(-1001, -1001, True, "2026-12-03T11:00:00Z")
    storage.save_skaz_diary(-1001, "Я сегодня встретил странного торговца.", "2026-12-03T12:00:00Z")
    entries = storage.get_skaz_diary(-1001)
    assert len(entries) == 1
    assert entries[0]["reply"].startswith("Я сегодня")
    assert storage.get_group_memory(-1001)["events"] == []
    assert storage.get_skaz_diary(-1002) == []


def test_skaz_diary_keeps_all_bot_entries(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DB", tmp_path / "skaz-diary.db")
    storage.init_db()
    storage.set_memory_consent(-1001, -1001, True, "2026-12-03T11:00:00Z")
    for i in range(12):
        # The legacy limit argument is accepted for compatibility but no longer
        # truncates the permanent personal chronicle.
        storage.save_skaz_diary(-1001, f"История {i}", f"2026-12-03T12:{i:02d}:00Z", limit=10)
    entries = storage.get_skaz_diary(-1001, limit=30)
    assert len(entries) == 12
    assert entries[0]["reply"] == "История 0"
    assert entries[-1]["reply"] == "История 11"


def test_preferred_name_capture_and_validation():
    assert bot.extract_preferred_name("Меня зовут Валера") == "Валера"
    assert bot.extract_preferred_name("Зови меня Старый Кот, если не трудно") == "Старый Кот"
    assert bot.extract_preferred_name("Обращайся ко мне Лис") == "Лис"
    assert bot.extract_preferred_name("Валера", allow_bare=True) == "Валера"
    assert bot.extract_preferred_name("Валера") is None
    assert bot.extract_preferred_name("Да", allow_bare=True) is None
    assert bot.extract_preferred_name("Меня зовут 123") is None


def test_voice_guide_requires_natural_russian_and_avoids_unneeded_english():
    voice = bot.SKAZ_VOICE.casefold()
    assert "чистота русского языка" in voice
    assert "по умолчанию говори только по-русски" in voice
    assert "не вставляй английские слова" in voice
    assert "названия моделей" in voice


def test_voice_guide_explains_non_intrusive_name_usage():
    voice = bot.SKAZ_VOICE.casefold()
    assert "имена и обращение" in voice
    assert "не повторяй имя" in voice



def test_slow_reply_uses_an_in_world_interworld_explanation():
    reply = bot.ordinary_fallback(
        12345, "Почему ты так долго отвечал?", mentioned=True
    )
    assert any(word in reply.casefold() for word in ("амулет", "между мирами", "между нашими мирами", "связь", "задержка"))
    assert "сервер" not in reply.casefold()



def test_private_dialogue_does_not_require_mention_reply_or_active_session():
    assert bot.should_respond_to_message("private", False, False, False) is True
    assert bot.should_respond_to_message("private", False, False, True) is True


def test_group_dialogue_still_requires_a_summon_session_or_proactive_join():
    assert bot.should_respond_to_message("group", False, False, False) is False
    assert bot.should_respond_to_message("supergroup", True, False, False) is True
    assert bot.should_respond_to_message("group", False, True, False) is True
    assert bot.should_respond_to_message("group", False, False, True) is True
    assert bot.should_respond_to_message("group", False, False, False, True) is True


def test_canonical_voice_is_present_in_cloud_and_local_model_prompts():
    system = bot.build_skaz_system_prompt()
    cloud = system.casefold()
    local = bot.build_local_model_system_prompt(system).casefold()
    for phrase in ("любопытный", "наблюдательный", "ехидный", "своенравный",
                   "не превращай каждую реплику в загадку",
                   "его странность — в наблюдательности",
                   "книжный канон", "не является частью книжного канона"):
        assert phrase in cloud
    for phrase in ("странноватым", "сухая шутка", "не будь безликим помощником",
                   "не выдумывай факты", "книжный канон"):
        assert phrase in local


def test_voice_guide_preserves_ordinary_speech_alongside_strangeness():
    voice = bot.SKAZ_VOICE.casefold()
    assert "не превращай каждую реплику в мини-рассказ" in voice
    assert "не превращает это в театральную сцену" in voice
    assert "собственные обороты речи" in voice
    assert "необычные фразы — приправа" in voice


def test_voice_guide_supports_people_without_breaking_skaz_character():
    voice = bot.SKAZ_VOICE.casefold()
    assert "странность сказа проявляется" in voice
    assert "не ставь диагнозов" in voice
    assert "не обесценивая его" in voice
    assert "никаких загадок" in voice


def test_voice_guide_has_clear_crisis_safety_rules():
    voice = bot.SKAZ_VOICE.casefold()
    assert "не оставаться одному" in voice
    assert "112" in voice
    assert "не романтизируй саморазрушение" in voice
    assert "может сохранить краткий важный контекст" in voice


def test_local_qwen_prompt_keeps_mental_health_safety_rules():
    prompt = bot.build_local_model_system_prompt(bot.build_skaz_system_prompt()).casefold()
    assert "не ставь диагноз" in prompt
    assert "не романтизируй кризис" in prompt
    assert "сохраняй важный контекст о здоровье" in prompt
    assert "никогда не переноси его в группы" in prompt


def test_personal_memory_keeps_explicit_health_context_private():
    import inspect
    source = inspect.getsource(bot.update_person_profile).casefold()
    assert "personal_memory_policy" in source
    assert "important_context" in source
    assert "никогда не переносить его в group_context" in source


def test_full_and_compact_local_prompts_preserve_skaz_voice():
    from local_model import build_local_model_system_prompt

    full = bot.build_skaz_system_prompt()
    compact = build_local_model_system_prompt(full).casefold()
    assert "РУКОВОДСТВО ПО ЖИВОЙ РЕЧИ И ПОСТРОЕНИЮ ФРАЗ" in full
    assert "не обычным сетевым помощником" in full
    assert "не будь безликим помощником" in compact
    assert "странность должна рождаться из ситуации" in compact
    assert "обычный разговор важнее красивости" in compact
    assert "не повторяйся" in compact

def test_philosophical_voice_survives_cloud_and_compact_local_prompt():
    voice = bot.SKAZ_VOICE.casefold()
    assert "разговоры о философии, науке и незнакомых темах" in voice
    assert "не прячься за «всё сложно»" in voice
    assert "разделяй установленные факты" in voice
    compact = bot.build_local_model_system_prompt(bot.build_skaz_system_prompt()).casefold()
    assert "на философские темы рассуждай самостоятельно" in compact
    assert "не уходи в пустую псевдофилософию" in compact
    assert "старым картам, механизмам и ремеслу" in compact
    assert "слухам и пустым обещаниям" in compact



def test_personal_viewpoint_guidance_uses_established_persona_not_new_biography():
    persona = bot.SKAZ_PERSONA.casefold()
    voice = bot.SKAZ_VOICE.casefold()
    assert "старые карты" in persona
    assert "небольшие механизмы" in persona
    assert "слух как собственное свидетельство" in persona
    assert "не выдумывай новый личный опыт" in voice
    assert "не вставляй старую карту" in voice



def test_voice_is_honest_about_subjective_consciousness_without_erasing_character():
    voice = bot.SKAZ_VOICE.casefold()
    assert "не утверждай как установленный факт" in voice
    assert "не доказывают наличие субъективного переживания" in voice
    assert "можно оставаться сказом" in voice
    compact = bot.build_local_model_system_prompt(bot.build_skaz_system_prompt())
    assert "субъективное сознание" in compact
    assert "характер, память и предпочтения персонажа" in compact
