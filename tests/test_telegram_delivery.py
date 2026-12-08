import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest

from telegram_delivery import send_reply_parts


class FakeTelegramMessage:
    def __init__(self, message_id):
        self.message_id = message_id


class FakeReplyTarget:
    def __init__(self, fail_on=None):
        self.calls = []
        self.fail_on = fail_on

    async def reply_text(self, text):
        self.calls.append(text)
        if self.fail_on == len(self.calls):
            raise RuntimeError("Telegram delivery failed")
        return FakeTelegramMessage(len(self.calls))


def test_send_reply_parts_delivers_in_order_and_returns_message_ids():
    target = FakeReplyTarget()
    result = asyncio.run(send_reply_parts(target, "unused", lambda _: ["часть 1", "часть 2"]))

    assert [part for part, _ in result] == ["часть 1", "часть 2"]
    assert [message.message_id for _, message in result] == [1, 2]
    assert target.calls == ["часть 1", "часть 2"]


def test_send_reply_parts_propagates_partial_telegram_failure():
    target = FakeReplyTarget(fail_on=2)

    with pytest.raises(RuntimeError, match="Telegram delivery failed"):
        asyncio.run(send_reply_parts(target, "unused", lambda _: ["часть 1", "часть 2", "часть 3"]))

    assert target.calls == ["часть 1", "часть 2"]
