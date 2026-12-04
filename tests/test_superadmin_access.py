from types import SimpleNamespace

import bot


def test_configured_superadmin_username_is_recognized_case_insensitively(monkeypatch):
    monkeypatch.setattr(bot, "SUPERADMIN_TELEGRAM_ID", "")
    monkeypatch.setattr(bot, "SUPERADMIN_USERNAME", "mkb10_f60_1")
    assert bot.is_superadmin_user(SimpleNamespace(id=123, username="MKB10_F60_1"))
    assert not bot.is_superadmin_user(SimpleNamespace(id=124, username="someone_else"))
    assert not bot.is_superadmin_user(None)


def test_configured_telegram_id_overrides_username_bootstrap(monkeypatch):
    monkeypatch.setattr(bot, "SUPERADMIN_USERNAME", "mkb10_f60_1")
    monkeypatch.setattr(bot, "SUPERADMIN_TELEGRAM_ID", "987654321")
    assert bot.is_superadmin_user(SimpleNamespace(id=987654321, username="renamed_account"))
    assert not bot.is_superadmin_user(SimpleNamespace(id=123, username="mkb10_f60_1"))
