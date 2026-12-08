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
