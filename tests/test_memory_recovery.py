import asyncio
from types import SimpleNamespace

import bot


def test_recovery_schedules_one_backlog_item_and_alternates_memory_scopes(monkeypatch):
    scheduled = []
    diagnostics = []
    monkeypatch.setattr(bot, "OPENROUTER_ENABLED", True)
    monkeypatch.setattr(bot, "free_model_quota", SimpleNamespace(is_blocked=lambda: False))
    monkeypatch.setattr(bot, "analysis_tasks", {})
    monkeypatch.setattr(bot, "person_analysis_tasks", {})
    monkeypatch.setattr(bot, "get_chats_with_pending_analysis", lambda **kwargs: [-1001])
    monkeypatch.setattr(bot, "get_users_with_pending_person_analysis", lambda **kwargs: [42])
    monkeypatch.setattr(bot, "schedule_analysis", lambda chat_id: scheduled.append(("group", chat_id)))
    monkeypatch.setattr(bot, "schedule_person_analysis", lambda user_id: scheduled.append(("person", user_id)))
    monkeypatch.setattr(bot, "record_diagnostic", lambda event, **fields: diagnostics.append((event, fields)))
    monkeypatch.setattr(bot.recover_pending_memory_work, "_prefer_person", False, raising=False)

    assert asyncio.run(bot.recover_pending_memory_work()) is True
    assert asyncio.run(bot.recover_pending_memory_work()) is True
    assert scheduled == [("group", -1001), ("person", 42)]
    assert [event for event, _ in diagnostics] == [
        "memory_analysis_recovered", "memory_analysis_recovered"
    ]


def test_recovery_respects_cloud_disabled_and_quota_blocked(monkeypatch):
    scheduled = []
    monkeypatch.setattr(bot, "analysis_tasks", {})
    monkeypatch.setattr(bot, "person_analysis_tasks", {})
    monkeypatch.setattr(bot, "get_chats_with_pending_analysis", lambda **kwargs: [-1001])
    monkeypatch.setattr(bot, "get_users_with_pending_person_analysis", lambda **kwargs: [42])
    monkeypatch.setattr(bot, "schedule_analysis", lambda chat_id: scheduled.append(chat_id))
    monkeypatch.setattr(bot, "schedule_person_analysis", lambda user_id: scheduled.append(user_id))

    monkeypatch.setattr(bot, "OPENROUTER_ENABLED", False)
    monkeypatch.setattr(bot, "free_model_quota", SimpleNamespace(is_blocked=lambda: False))
    assert asyncio.run(bot.recover_pending_memory_work()) is False

    monkeypatch.setattr(bot, "OPENROUTER_ENABLED", True)
    monkeypatch.setattr(bot, "free_model_quota", SimpleNamespace(is_blocked=lambda: True))
    assert asyncio.run(bot.recover_pending_memory_work()) is False
    assert scheduled == []
