"""Entry point for the embedded Android Python runtime."""
import asyncio
import logging
import os
from pathlib import Path
import sys


def run_bot(telegram_token, openrouter_key, model, data_dir, lore_dir, github_token=''):
    data = Path(str(data_dir))
    lore = Path(str(lore_dir))
    data.mkdir(parents=True, exist_ok=True)
    if not lore.is_dir():
        raise RuntimeError("Локальная папка lore не найдена")
    os.environ["TELEGRAM_BOT_TOKEN"] = str(telegram_token)
    os.environ["OPENROUTER_API_KEY"] = str(openrouter_key)
    os.environ["OPENROUTER_MODEL"] = str(model or "openrouter/free")
    if github_token:
        os.environ["SKAZ_GITHUB_TOKEN"] = str(github_token)
    else:
        os.environ.pop("SKAZ_GITHUB_TOKEN", None)
    os.environ["SKAZ_DATA_DIR"] = str(data)
    os.environ["SKAZ_LORE_DIR"] = str(lore)
    os.environ["SKAZ_STATUS_FILE"] = str(data / "status.txt")
    os.chdir(str(data))
    from logging.handlers import RotatingFileHandler
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.INFO)
    for existing in list(root_logger.handlers):
        root_logger.removeHandler(existing)
        try:
            existing.close()
        except Exception:
            pass
    file_handler = RotatingFileHandler(
        str(data / "bot.log"), maxBytes=2 * 1024 * 1024,
        backupCount=2, encoding="utf-8"
    )
    file_handler.setFormatter(logging.Formatter(
        "%(asctime)s %(levelname)s %(name)s: %(message)s"
    ))
    root_logger.addHandler(file_handler)
    def write_status(message):
        (data / "status.txt").write_text(message + "\n", encoding="utf-8")
    write_status("Python загружен. Подключаюсь к Telegram…")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    # Chaquopy exposes repository-root Python modules through its importer.
    # Add the app-private data folder first for writable runtime state.
    if str(data) not in sys.path:
        sys.path.insert(0, str(data))
    try:
        import bot
        write_status("Модули Сказа загружены. Запускаю Telegram polling…")
    except Exception as error:
        write_status("Ошибка загрузки модулей: " + type(error).__name__ + ": " + str(error)[:400])
        raise
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        bot.main()
    finally:
        loop.close()
