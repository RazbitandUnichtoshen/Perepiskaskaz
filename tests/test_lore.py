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
