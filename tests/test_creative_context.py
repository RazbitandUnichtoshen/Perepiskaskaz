import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import creative_context


def test_load_creative_docs_reads_nested_markdown(tmp_path):
    (tmp_path / "adventures").mkdir()
    (tmp_path / "README.md").write_text("# Правила", encoding="utf-8")
    (tmp_path / "adventures" / "rain.md").write_text(
        "# Сосед по дождю\n\nЛевен знакомится со Сказом постепенно.",
        encoding="utf-8",
    )
    docs = creative_context.load_creative_docs(tmp_path)
    assert {name for name, _ in docs} == {"README.md", "adventures/rain.md"}


def test_relevant_creative_finds_specific_story_and_marks_it_as_draft():
    docs = [
        ("ADVENTURE_06_NEIGHBOR_IN_THE_RAIN.md",
         "# Сосед по дождю\n\nЛевен и Сказ постепенно знакомятся "
         "через небольшую взаимную помощь."),
        ("DIALOGUE_BANK.md",
         "# Реплики\n\nСказ может ответить сухой шуткой."),
    ]
    result = creative_context.relevant_creative("Левен сосед по дождю", docs)
    assert "ADVENTURE_06_NEIGHBOR_IN_THE_RAIN.md" in result
    assert "НЕУТВЕРЖДЁННЫЕ" in result
    assert "не книжный канон" in result
    assert "постепенно знакомятся" in result


def test_relevant_creative_returns_empty_for_unrelated_query():
    docs = [("story.md", "# Письмо\n\nПочтальон нашёл старое письмо.")]
    assert creative_context.relevant_creative("как сварить суп", docs) == ""


def test_creative_retrieval_never_mutates_input_docs():
    docs = [("story.md", "# Письмо\n\nСказ нашёл письмо без адреса.")]
    before = list(docs)
    creative_context.relevant_creative("письмо без адреса", docs)
    assert docs == before


def test_repository_workshop_loads_and_retrieves_neighbor_in_the_rain():
    assert len(creative_context.CREATIVE_DOCS) >= 10
    result = creative_context.relevant_creative(
        "Левен сосед дождь знакомство постепенно", creative_context.CREATIVE_DOCS
    )
    assert "ADVENTURE_06_NEIGHBOR_IN_THE_RAIN.md" in result
    assert "НЕУТВЕРЖДЁННЫЕ" in result


def test_repository_workshop_retrieves_day_without_stories_as_draft():
    result = creative_context.relevant_creative(
        "Сказ сегодня никому ничего не рассказывать",
        creative_context.CREATIVE_DOCS,
    )
    assert "ADVENTURE_05_A_DAY_WITHOUT_STORIES.md" in result
    assert "не события, уже пережитые Сказом" in result


def test_generic_skaz_story_request_does_not_pull_unrelated_drafts():
    docs = [
        ("ADVENTURE_05_A_DAY_WITHOUT_STORIES.md",
         "# День без историй\n\nСказ сегодня никому ничего не рассказывает."),
        ("DIALOGUE_BANK.md",
         "# Реплики\n\nСказ может ответить сухой шуткой."),
    ]
    assert creative_context.relevant_creative("Сказ расскажи что-нибудь", docs) == ""


def test_repository_workshop_retrieves_personal_hobbies_without_confirming_them():
    result = creative_context.relevant_creative(
        "Сказ чинит сломанную вещь, ремонт, Левен",
        creative_context.CREATIVE_DOCS,
    )
    assert "SKAZ_PERSONAL_QUESTS_AND_HOBBIES.md" in result
    assert "НЕУТВЕРЖДЁННЫЕ" in result
    assert "не книжный канон" in result


def test_relationship_reference_does_not_turn_proposed_friendship_into_fact():
    docs = [
        ("RELATIONSHIPS_AND_SOCIAL_CIRCLE.md",
         "# Отношения и доверие\n\n"
         "Левен и Сказ могут стать друзьями; возможны дружба, приятельство "
         "или доброжелательная дистанция. Это варианты, не установленный факт. "
         "Доверие растёт только после прожитых поступков.")
    ]
    result = creative_context.relevant_creative(
        "Левен и Сказ дружба доверие отношения",
        docs,
    )
    assert "RELATIONSHIPS_AND_SOCIAL_CIRCLE.md" in result
    assert "возможны" in result.casefold() or "варианты" in result.casefold()

def test_relevant_creative_reloads_new_markdown_without_process_restart(tmp_path, monkeypatch):
    (tmp_path / "runtime").mkdir()
    monkeypatch.setattr(creative_context, "CREATIVE_DIR", tmp_path)
    monkeypatch.setattr(creative_context, "CREATIVE_DOCS", list(creative_context.CREATIVE_DOCS))
    (tmp_path / "runtime" / "new_story.md").write_text(
        "# Новый сосед\n\nЛевен нашёл сломанный табурет у мастерской.",
        encoding="utf-8",
    )
    result = creative_context.relevant_creative("Левен сломанный табурет мастерская")
    assert "runtime/new_story.md" in result
    assert "Левен нашёл сломанный табурет" in result


def test_runtime_metadata_with_nested_json_is_not_retrieved_as_literature():
    source = (
        "# История\n\nЛевен бережно хранит старые записи.\n\n"
        "<!-- SKAZ_LIFE_STORY\n"
        '{"story_id":"demo","participants":[{"id":"leven","name":"Левен",'
        '"relationship_effects":{"leven":{"trust_delta":2}}}]}\n'
        "SKAZ_LIFE_STORY -->"
    )
    chunks = creative_context._chunks([("story.md", source)])
    combined = "\n".join(item[2] for item in chunks)
    assert "Левен бережно хранит старые записи" in combined
    assert "SKAZ_LIFE_STORY" not in combined
    assert "trust_delta" not in combined

def test_new_creative_markdown_is_visible_without_process_restart(tmp_path, monkeypatch):
    monkeypatch.setattr(creative_context, "CREATIVE_DIR", tmp_path)
    (tmp_path / "first.md").write_text(
        "# Первая история\\n\\nСказ встретил мастера вывесок.", encoding="utf-8"
    )
    first = creative_context.relevant_creative("мастер вывесок")
    assert "first.md" in first

    (tmp_path / "second.md").write_text(
        "# Танцы\\n\\nСказ заинтересовался уроками танца.", encoding="utf-8"
    )
    second = creative_context.relevant_creative("уроки танца")
    assert "second.md" in second
    assert "first.md" not in second


def test_situational_dialogue_bank_is_retrieved_for_refusal_and_disagreement():
    result = creative_context.relevant_creative(
        "Сказ должен отказать собеседнику без давления, признать ошибку и не соглашаться автоматически"
    )
    assert "DIALOGUE_BANK_02_SITUATIONAL_RESPONSES.md" in result
    assert "не соглашаться автоматически" in result or "не давить" in result
