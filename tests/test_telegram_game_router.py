import sys
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from telegram_game.content import get_campaign
from telegram_game.models import GameSession
from telegram_game.router import _keyboard, _private_identity


def test_game_keyboard_uses_versioned_callbacks_within_telegram_limit():
    campaign = replace(
        get_campaign("unaddressed_letter", include_disabled=True),
        enabled=True,
    )
    session = GameSession.new(12345, campaign)
    scene = campaign.scenes["letter_found"]

    markup = _keyboard(session, scene)

    assert markup is not None
    assert len(markup.inline_keyboard) == len(scene.choices)
    for row in markup.inline_keyboard:
        for button in row:
            payload = button.callback_data
            assert payload.startswith("tg_game:0:letter_found:")
            assert len(payload.encode("utf-8")) <= 64


def test_game_router_accepts_only_private_human_identity():
    class User:
        id = 12345
        is_bot = False

    class Chat:
        def __init__(self, chat_type):
            self.type = chat_type

    class Update:
        effective_user = User()

        def __init__(self, chat_type):
            self.effective_chat = Chat(chat_type)

    assert _private_identity(Update("private")) == 12345
    assert _private_identity(Update("group")) is None

    User.is_bot = True
    assert _private_identity(Update("private")) is None
