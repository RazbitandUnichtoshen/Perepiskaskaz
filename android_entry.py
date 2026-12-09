"""Entry point for the embedded Android Python runtime."""
import asyncio
import logging
import os
from pathlib import Path
import sys


def configure_runtime_paths(data_dir, lore_dir):
    """Bind the embedded runtime to the app-private writable data directory."""
    data = Path(str(data_dir)).resolve()
    lore = Path(str(lore_dir)).resolve()
    data.mkdir(parents=True, exist_ok=True)
    if not lore.is_dir():
        raise RuntimeError("Локальная папка lore не найдена")
    os.environ["SKAZ_DATA_DIR"] = str(data)
    os.environ["SKAZ_LORE_DIR"] = str(lore)
    os.environ["SKAZ_CREATIVE_DIR"] = str(data / "creative")
    os.environ["SKAZ_STATUS_FILE"] = str(data / "status.txt")
    return data, lore


def run_bot(telegram_token, openrouter_key, model, data_dir, lore_dir, github_token='', local_model_path='', openrouter_enabled=True):
    data, lore = configure_runtime_paths(data_dir, lore_dir)
    os.environ["TELEGRAM_BOT_TOKEN"] = str(telegram_token)
    os.environ["OPENROUTER_API_KEY"] = str(openrouter_key)
    os.environ["OPENROUTER_MODEL"] = str(model or "openrouter/free")
    os.environ["SKAZ_OPENROUTER_ENABLED"] = "1" if bool(openrouter_enabled) else "0"
    os.environ["SKAZ_LOCAL_MODEL_PATH"] = str(local_model_path or "")
    if github_token:
        os.environ["SKAZ_GITHUB_TOKEN"] = str(github_token)
    else:
        os.environ.pop("SKAZ_GITHUB_TOKEN", None)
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
    local_runtime = None
    if local_model_path and Path(str(local_model_path)).is_file():
        candidate_runtime = None
        try:
            from java import jclass
            candidate_runtime = jclass("com.skaz.manager.LocalModelRuntime")
            backend = candidate_runtime.initialize(str(local_model_path))
            local_runtime = candidate_runtime
            logging.getLogger("chronicle").info("Local model ready; backend=%s", str(backend))
            os.environ["SKAZ_LOCAL_LLM_AVAILABLE"] = "1"
        except Exception as error:
            if candidate_runtime is not None:
                try:
                    candidate_runtime.shutdown()
                except Exception:
                    pass
            os.environ.pop("SKAZ_LOCAL_LLM_AVAILABLE", None)
            logging.getLogger("chronicle").warning(
                "Local model unavailable; using offline core (%s)", type(error).__name__
            )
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
        if local_runtime is not None:
            try:
                local_runtime.shutdown()
            except Exception:
                logging.getLogger("chronicle").warning("Local model shutdown failed")
        loop.close()

async def serve_local_chat(bot_module, data_dir):
    """Run the shared local-chat pipeline, world clock and memory recovery without Telegram."""
    await asyncio.gather(
        bot_module.android_chat_loop(
            data_dir, bot_module.SUPERADMIN_TELEGRAM_ID,
            bot_module.process_local_chat_message,
            diagnostic=bot_module.record_diagnostic,
            history_loader=bot_module.local_chat_history,
            history_migrator=bot_module.import_legacy_local_chat_history,
        ),
        # These loops update local state only; they never create a Telegram client.
        bot_module.living_world_loop(None),
        bot_module.memory_analysis_recovery_loop(),
    )


def run_local_chat(openrouter_key, model, data_dir, lore_dir, github_token='', local_model_path='', openrouter_enabled=True):
    """Run the in-app conversation engine without creating or contacting a Telegram client."""
    data, lore = configure_runtime_paths(data_dir, lore_dir)
    os.environ["TELEGRAM_BOT_TOKEN"] = ""
    os.environ["OPENROUTER_API_KEY"] = str(openrouter_key or "")
    os.environ["OPENROUTER_MODEL"] = str(model or "openrouter/free")
    os.environ["SKAZ_OPENROUTER_ENABLED"] = "1" if bool(openrouter_enabled) else "0"
    os.environ["SKAZ_LOCAL_MODEL_PATH"] = str(local_model_path or "")
    if github_token:
        os.environ["SKAZ_GITHUB_TOKEN"] = str(github_token)
    else:
        os.environ.pop("SKAZ_GITHUB_TOKEN", None)

    creative_dir = data / "creative"
    if not creative_dir.is_dir():
        raise RuntimeError("Папка creative не скопирована в хранилище приложения")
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
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    if str(data) not in sys.path:
        sys.path.insert(0, str(data))

    def write_status(message):
        (data / "status.txt").write_text(message + "\n", encoding="utf-8")

    write_status("Запускаю локальное ядро Сказа…")
    local_runtime = None
    loop = None
    try:
        if local_model_path and Path(str(local_model_path)).is_file():
            candidate_runtime = None
            try:
                from java import jclass
                candidate_runtime = jclass("com.skaz.manager.LocalModelRuntime")
                backend = candidate_runtime.initialize(str(local_model_path))
                local_runtime = candidate_runtime
                logging.getLogger("chronicle").info("Local model ready; backend=%s", str(backend))
                os.environ["SKAZ_LOCAL_LLM_AVAILABLE"] = "1"
            except Exception as error:
                if candidate_runtime is not None:
                    try:
                        candidate_runtime.shutdown()
                    except Exception:
                        pass
                os.environ.pop("SKAZ_LOCAL_LLM_AVAILABLE", None)
                logging.getLogger("chronicle").warning(
                    "Local model unavailable; offline core remains available (%s)",
                    type(error).__name__,
                )

        import bot
        from creative_context import refresh_creative_docs, creative_doc_status
        docs = refresh_creative_docs()
        status = creative_doc_status()
        logging.getLogger("chronicle").info(
            "Local chat startup: creative_docs=%s creative_dir_exists=%s lore_docs=%s",
            len(docs), status["directory_exists"], len(bot.LORE_DOCS),
        )
        if not docs:
            raise RuntimeError(
                "Не удалось найти Markdown-файлы творческой мастерской в " + str(creative_dir)
            )
        bot.init_db()
        database_health = bot.record_sqlite_health()
        if (not database_health.get("readable") or database_health.get("quick_check") != ["ok"]
                or database_health.get("integrity_check") != ["ok"]):
            logging.getLogger("chronicle").error(
                "Local chat database health check failed; details recorded without conversation data"
            )
        bot.write_runtime_status("Локальный чат Сказа готов. Telegram не используется.")
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        loop.run_until_complete(serve_local_chat(bot, data))
    except Exception as error:
        write_status("Ошибка локального чата: " + type(error).__name__ + ": " + str(error)[:350])
        logging.getLogger("chronicle").exception("Local Android chat runtime failed")
        raise
    finally:
        if loop is not None:
            try:
                loop.close()
            except Exception:
                pass
        if local_runtime is not None:
            try:
                local_runtime.shutdown()
            except Exception:
                logging.getLogger("chronicle").warning("Local model shutdown failed")

