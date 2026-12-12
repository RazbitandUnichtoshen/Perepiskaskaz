import asyncio
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest

from telegram_game import router
from telegram_game.content import campaign_from_dict
from telegram_game.models import GameSession
from telegram_game.repository import load_session


class FakeMessage:
    def __init__(self):
        self.sent = []

    async def reply_text(self, text, reply_markup=None):
        self.sent.append((text, reply_markup))


class FakeUpdate:
    def __init__(self, update_id=1, user_id=777):
        self.effective_user = SimpleNamespace(id=user_id, is_bot=False)
        self.effective_chat = SimpleNamespace(type="private")
        self.effective_message = FakeMessage()
        self.update_id = update_id


@pytest.fixture
def db(monkeypatch):
    import sqlite3
    from contextlib import contextmanager

    connection = sqlite3.connect(":memory:", check_same_thread=False, isolation_level=None)
    connection.row_factory = sqlite3.Row

    @contextmanager
    def fake_connect():
        yield connection

    monkeypatch.setattr(router, "connect", fake_connect)
    return fake_connect


def _play(update, args=(), allow_draft=True):
    asyncio.run(router.start_game(update, SimpleNamespace(args=list(args)), allow_draft=allow_draft))
    return update.effective_message.sent


def test_play_without_argument_opens_the_first_campaign(db):
    sent = _play(FakeUpdate())

    assert "Почтовом доме" in sent[0][0]


def test_play_with_campaign_argument_opens_that_campaign(db):
    sent = _play(FakeUpdate(), ["neighbor_in_the_rain"])

    assert "Левен" in sent[0][0]
    rows = sent[0][1].inline_keyboard
    choice_rows = [row for row in rows if ":m_" not in row[0].callback_data]
    assert len(choice_rows) == 5
    with db() as connection:
        assert load_session(connection, 777, "neighbor_in_the_rain") is not None
        assert load_session(connection, 777, "unaddressed_letter") is None


def test_unknown_campaign_is_not_opened(db):
    sent = _play(FakeUpdate(), ["no_such_campaign"])

    assert "ещё готовится" in sent[0][0]


def test_published_check_still_applies_without_allow_draft(db):
    sent = _play(FakeUpdate(), ["neighbor_in_the_rain"], allow_draft=False)

    assert "ещё готовится" in sent[0][0]


def test_second_campaign_waits_until_the_first_is_finished(db):
    _play(FakeUpdate(1))
    sent = _play(FakeUpdate(2), ["neighbor_in_the_rain"])

    assert "другая история" in sent[0][0]
    with db() as connection:
        assert load_session(connection, 777, "neighbor_in_the_rain") is None


def test_free_text_moves_inside_the_current_campaign(db):
    _play(FakeUpdate(1), ["neighbor_in_the_rain"])
    update = FakeUpdate(2)

    handled = asyncio.run(router.handle_active_game_message(update, SimpleNamespace(args=[]), "Уйти"))

    assert handled is True
    assert "Тогда я пойду" in update.effective_message.sent[0][0]
    with db() as connection:
        assert load_session(connection, 777, "neighbor_in_the_rain").status == "completed"


def test_pause_and_resume_follow_the_current_campaign(db):
    _play(FakeUpdate(1), ["neighbor_in_the_rain"])
    pause = FakeUpdate(2)
    asyncio.run(router.pause_game(pause, SimpleNamespace(args=[])))
    resume = FakeUpdate(3)
    asyncio.run(router.resume_game(resume, SimpleNamespace(args=[])))

    assert "отложим" in pause.effective_message.sent[0][0]
    assert "Я вернулся" in resume.effective_message.sent[0][0]
    assert "Левен" in resume.effective_message.sent[0][0]


def test_keyboard_hides_locked_choices_and_reveals_them_after_pickup():
    campaign = campaign_from_dict({
        "campaign_id": "lock_test", "title": "Lock", "enabled": True, "start_scene_id": "a",
        "scenes": [
            {"scene_id": "a", "text": "A", "choices": [
                {"choice_id": "free", "label": "Free", "next_scene_id": "a"},
                {"choice_id": "locked", "label": "Locked", "next_scene_id": "a",
                 "requires": [{"type": "has_item", "item_id": "key"}]},
            ]},
        ],
    })
    session = GameSession.new(1, campaign)

    assert [row[0].text for row in router._keyboard(session, campaign.scenes["a"]).inline_keyboard] == ["Free"]
    session.state["inventory"]["key"] = {"name": "Key", "quantity": 1}
    assert [row[0].text for row in router._keyboard(session, campaign.scenes["a"]).inline_keyboard] == ["Free", "Locked"]
