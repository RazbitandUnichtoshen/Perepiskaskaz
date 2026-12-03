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
    long_text = "# Глава о Сквознике\n\n" + ("В этой главе Сквозник идёт через Оборот. " * 180)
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
            ("characters.md", "# Сквозник\n\nСквозник знает дорогу в загробный мир."),
            ("other.md", "# Лавка\n\nНа прилавке лежат старые лампы."),
        ],
    )
    result = bot.relevant_lore("Что известно о Сквозника?")
    assert "Сквозник знает дорогу" in result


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
