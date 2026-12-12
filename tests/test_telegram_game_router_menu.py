import asyncio
import sqlite3
import sys
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest

from telegram_game import router
from telegram_game.content import get_campaign
from telegram_game.models import GameSession
from telegram_game.repository import load_session

CAMPAIGN_IDS = ("unaddressed_letter", "neighbor_in_the_rain", "debt_of_support")


class FakeMessage:
    def __init__(self):
        self.sent = []

    async def reply_text(self, text, reply_markup=None):
        self.sent.append((text, reply_markup))


class FakeQuery:
    def __init__(self, data):
        self.data = data
        self.message = FakeMessage()
        self.answers = []
        self.keyboard_removed = False

    async def answer(self, text=None, show_alert=False):
        self.answers.append((text, show_alert))

    async def edit_message_reply_markup(self, reply_markup=None):
        self.keyboard_removed = reply_markup is None


def _update(query, update_id, user_id=777):
    return SimpleNamespace(
        callback_query=query,
        effective_user=SimpleNamespace(id=user_id, is_bot=False),
        effective_chat=SimpleNamespace(type="private"),
        effective_message=query.message,
        update_id=update_id,
    )


@pytest.fixture
def db(monkeypatch):
    connection = sqlite3.connect(":memory:", check_same_thread=False, isolation_level=None)
    connection.row_factory = sqlite3.Row

    @contextmanager
    def fake_connect():
        yield connection

    monkeypatch.setattr(router, "connect", fake_connect)
    return fake_connect


def _start(db_, update_id=1):
    query = FakeQuery("start")
    update = _update(query, update_id)
    start_update = SimpleNamespace(
        effective_user=update.effective_user,
        effective_chat=update.effective_chat,
        effective_message=query.message,
        update_id=update_id,
    )
    asyncio.run(router.start_game(start_update, SimpleNamespace(args=["neighbor_in_the_rain"]), allow_draft=True))
    with db_() as connection:
        return load_session(connection, 777, "neighbor_in_the_rain")


def _press(session, action, update_id, version=None, scene_id=None):
    data = f"tg_game:{session.version if version is None else version}:{scene_id or session.scene_id}:{action}"
    query = FakeQuery(data)
    asyncio.run(router.handle_game_callback(_update(query, update_id), SimpleNamespace(args=[])))
    return query


def test_scene_markup_adds_menu_rows_after_choices():
    campaign = replace(get_campaign("debt_of_support", include_disabled=True), enabled=True)
    session = GameSession.new(1, campaign)
    scene = campaign.scenes["pinta"]

    rows = router._scene_markup(session, scene).inline_keyboard
    callbacks = [button.callback_data for row in rows for button in row]

    assert len(rows) == len(scene.choices) + 2
    assert [c.rsplit(":", 1)[1] for c in callbacks[-4:]] == ["m_pause", "m_inv", "m_quests", "m_stop"]
    assert all(c.startswith("tg_game:") and len(c.encode("utf-8")) <= 64 for c in callbacks)


def test_terminal_scene_has_no_menu():
    campaign = replace(get_campaign("debt_of_support", include_disabled=True), enabled=True)
    session = GameSession.new(1, campaign)

    assert router._scene_markup(session, campaign.scenes["ending_balanced"]) is None


@pytest.mark.parametrize("campaign_id", CAMPAIGN_IDS)
def test_authored_choices_never_use_the_reserved_menu_prefix(campaign_id):
    campaign = get_campaign(campaign_id, include_disabled=True)

    for scene in campaign.scenes.values():
        for choice in scene.choices:
            assert not choice.choice_id.startswith(router.MENU_PREFIX), (campaign_id, scene.scene_id)


def test_menu_inventory_answers_and_keeps_the_story_untouched(db):
    session = _start(db)
    query = _press(session, "m_inv", 2)

    assert query.message.sent
    with db() as connection:
        after = load_session(connection, 777, "neighbor_in_the_rain")
    assert (after.version, after.status, after.scene_id) == (session.version, "active", session.scene_id)


def test_menu_quests_replies(db):
    session = _start(db)
    query = _press(session, "m_quests", 2)

    assert query.message.sent


def test_menu_pause_pauses_and_removes_keyboard(db):
    session = _start(db)
    query = _press(session, "m_pause", 2)

    assert query.keyboard_removed is True
    with db() as connection:
        assert load_session(connection, 777, "neighbor_in_the_rain").status == "paused"


def test_menu_stop_asks_for_confirmation_first(db):
    session = _start(db)
    query = _press(session, "m_stop", 2)

    text, markup = query.message.sent[0]
    labels = [button.callback_data.rsplit(":", 1)[1] for row in markup.inline_keyboard for button in row]
    assert labels == ["m_stop_yes", "m_stop_no"]
    with db() as connection:
        assert load_session(connection, 777, "neighbor_in_the_rain").status == "active"


def test_confirmed_stop_abandons_the_story(db):
    session = _start(db)
    _press(session, "m_stop", 2)
    query = _press(session, "m_stop_yes", 3)

    assert query.keyboard_removed is True
    with db() as connection:
        assert load_session(connection, 777, "neighbor_in_the_rain").status == "abandoned"


def test_stale_confirmation_does_not_stop_the_story(db):
    session = _start(db)
    query = _press(session, "m_stop_yes", 2, version=session.version + 5)

    assert query.answers[-1][1] is True
    with db() as connection:
        assert load_session(connection, 777, "neighbor_in_the_rain").status == "active"


def test_declined_stop_keeps_the_story_active(db):
    session = _start(db)
    query = _press(session, "m_stop_no", 2)

    assert query.keyboard_removed is True
    with db() as connection:
        assert load_session(connection, 777, "neighbor_in_the_rain").status == "active"
