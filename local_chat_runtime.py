"""Shared, Telegram-free startup checks for Windows and Android local chat."""
from __future__ import annotations

import logging
from pathlib import Path

log = logging.getLogger("chronicle.local_chat_runtime")


def initialize_local_chat_runtime(bot_module, data_dir, *, ready_message):
    """Initialize the same creative and SQLite prerequisites on every local-chat platform.

    Platform shells configure their own app-private data/lore paths and optional
    model runtime first. This function owns the shared Python-core startup checks.
    It never creates a Telegram client or starts polling.
    """
    from creative_context import refresh_creative_docs

    data = Path(data_dir).resolve()
    creative_dir = Path(__import__("os").environ.get(
        "SKAZ_CREATIVE_DIR", str(data / "creative")
    )).resolve()
    documents = refresh_creative_docs()
    if not documents:
        raise RuntimeError(
            "Не удалось загрузить творческую мастерскую Сказа: " + str(creative_dir)
        )

    bot_module.init_db()
    health = bot_module.record_sqlite_health()
    healthy = (
        bool(health.get("readable"))
        and health.get("quick_check") == ["ok"]
        and health.get("integrity_check") == ["ok"]
    )
    if not healthy:
        log.error(
            "Local chat SQLite health check did not pass; details recorded without conversation data"
        )
    else:
        log.info(
            "Local chat SQLite health check passed; database_size_bytes=%s",
            health.get("size_bytes", 0),
        )

    bot_module.write_runtime_status(ready_message)
    log.info(
        "Local chat core initialized: creative_documents=%s data_directory_exists=%s",
        len(documents), data.is_dir(),
    )
    return {
        "creative_documents": len(documents),
        "database_health": health,
        "database_healthy": healthy,
    }
