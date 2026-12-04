"""Entry point for the embedded Android Python runtime."""
import asyncio
import logging
import os
from pathlib import Path
import sys


def run_bot(telegram_token, openrouter_key, model, data_dir, lore_dir):
    data = Path(str(data_dir))
    lore = Path(str(lore_dir))
    data.mkdir(parents=True, exist_ok=True)
    if not lore.is_dir():
        raise RuntimeError("Локальная папка lore не найдена")
    os.environ["TELEGRAM_BOT_TOKEN"] = str(telegram_token)
    os.environ["OPENROUTER_API_KEY"] = str(openrouter_key)
    os.environ["OPENROUTER_MODEL"] = str(model or "openrouter/free")
    os.environ["SKAZ_DATA_DIR"] = str(data)
    os.environ["SKAZ_LORE_DIR"] = str(lore)
    os.chdir(str(data))
    logging.basicConfig(
        filename=str(data / "bot.log"),
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        encoding="utf-8",
    )
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    # Chaquopy exposes repository-root Python modules through its importer.
    # Add the app-private data folder first for writable runtime state.
    if str(data) not in sys.path:
        sys.path.insert(0, str(data))
    import bot
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        bot.main()
    finally:
        loop.close()
