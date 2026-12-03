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
    assert "".join(chunks).replace(" ", "") == text.replace(" ", "").replace("\n", "")
