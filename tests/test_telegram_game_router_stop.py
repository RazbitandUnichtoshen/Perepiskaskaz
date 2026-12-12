import asyncio
import sqlite3
import sys
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest

from telegram_game import router
from telegram_game.repository import event_history, load_session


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
    connection = sqlite3.connect(":memory:", check_same_thread=False, isolation_level=None)
    connection.row_factory = sqlite3.Row

    @contextmanager
    def fake_connect():
        yield connection

    monkeypatch.setattr(router, "connect", fake_connect)
    return fake_connect


def _play(update_id, *args):
    update = FakeUpdate(update_id)
    asyncio.run(router.start_game(update, SimpleNamespace(args=list(args)), allow_draft=True))
    return update.effective_message.sent


def test_stop_abandons_the_current_story_and_keeps_its_history(db):
    _play(1, "neighbor_in_the_rain")
    sent = _play(2, "stop")

    assert "оставляем" in sent[0][0]
    with db() as connection:
        session = load_session(connection, 777, "neighbor_in_the_rain")
        assert session.status == "abandoned"
        assert event_history(connection, 777, "neighbor_in_the_rain")[-1]["choice_id"] == "__status_abandoned__"


def test_another_story_can_start_after_stop(db):
    _play(1, "neighbor_in_the_rain")
    _play(2, "stop")
    sent = _play(3)

    assert "Почтовом доме" in sent[0][0]


def test_stop_without_a_story_says_so(db):
    sent = _play(1, "stop")

    assert "нет незаконченной" in sent[0][0]


def test_second_stop_has_nothing_to_close(db):
    _play(1, "neighbor_in_the_rain")
    _play(2, "stop")
    sent = _play(3, "стоп")

    assert "нет незаконченной" in sent[0][0]


def test_paused_story_can_be_stopped(db):
    _play(1, "neighbor_in_the_rain")
    pause = FakeUpdate(2)
    asyncio.run(router.pause_game(pause, SimpleNamespace(args=[])))
    sent = _play(3, "stop")

    assert "оставляем" in sent[0][0]
    with db() as connection:
        assert load_session(connection, 777, "neighbor_in_the_rain").status == "abandoned"


def test_abandoned_story_is_not_restarted_from_scratch(db):
    _play(1, "neighbor_in_the_rain")
    _play(2, "stop")
    sent = _play(3, "neighbor_in_the_rain")

    assert "уже завершена" in sent[0][0]


def test_free_text_is_not_routed_to_an_abandoned_story(db):
    _play(1, "neighbor_in_the_rain")
    _play(2, "stop")
    update = FakeUpdate(3)

    handled = asyncio.run(router.handle_active_game_message(update, SimpleNamespace(args=[]), "Уйти"))

    assert handled is False
    assert update.effective_message.sent == []
