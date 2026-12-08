import bot


def test_canonical_retrieval_reuses_index_and_invalidates_changed_lore(monkeypatch):
    monkeypatch.setattr(
        bot,
        "LORE_DOCS",
        [("lore/books/test.md", "## Амулет Сквозника\n\nСквозник спрятал древний амулет у ворот.")],
    )
    bot._build_lore_index.cache_clear()
    try:
        first = bot.relevant_lore("амулет")
        assert "Амулет Сквозника" in first
        assert bot._build_lore_index.cache_info().misses == 1

        second = bot.relevant_lore("сквозник")
        assert "Амулет Сквозника" in second
        info = bot._build_lore_index.cache_info()
        assert info.misses == 1
        assert info.hits == 1

        monkeypatch.setattr(
            bot,
            "LORE_DOCS",
            [("lore/books/updated.md", "## Новый ключ\n\nКлюч открывает северные ворота.")],
        )
        updated = bot.relevant_lore("ключ")
        assert "Новый ключ" in updated
        info = bot._build_lore_index.cache_info()
        assert info.misses == 2
        assert info.currsize == 1
    finally:
        bot._build_lore_index.cache_clear()
