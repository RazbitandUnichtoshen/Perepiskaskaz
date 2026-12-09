"""Shared AI runtime coordination state and status-file output."""
import asyncio
import os
import threading
from pathlib import Path


class AIRuntimeState:
    """Process-local synchronization and quota-notice state for AI requests."""

    def __init__(self):
        self.request_lock = asyncio.Lock()
        self.local_model_lock = threading.Lock()
        self.daily_quota_notice_sent = set()

    def health_snapshot(self):
        """Return operational lock/counter state without exposing chat identifiers."""
        return {
            "request_lock_locked": bool(self.request_lock.locked()),
            "local_model_lock_locked": bool(self.local_model_lock.locked()),
            "quota_notice_count": len(self.daily_quota_notice_sent),
        }

    def mark_daily_quota_notice(self, chat_id):
        """Return True only for the first quota notice in a chat this process."""
        if chat_id in self.daily_quota_notice_sent:
            return False
        self.daily_quota_notice_sent.add(chat_id)
        return True


def write_status_file(message, status_path=None, logger=None):
    """Write a one-line runtime status; return False when disabled or unavailable."""
    target = str(status_path if status_path is not None else os.getenv("SKAZ_STATUS_FILE", "")).strip()
    if not target:
        return False
    try:
        Path(target).write_text(str(message).strip() + "\n", encoding="utf-8")
        return True
    except OSError:
        if logger is not None:
            logger.exception("Cannot write Android runtime status")
        return False
