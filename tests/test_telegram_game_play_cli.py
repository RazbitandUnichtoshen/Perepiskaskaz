import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from telegram_game.play_cli import list_campaign_ids, play


def _run(campaign_id, lines):
    feed = iter(lines)
    out = []

    def fake_input(prompt=""):
        try:
            return next(feed)
        except StopIteration:
            raise EOFError

    session = play(campaign_id, input_fn=fake_input, output_fn=out.append)
    return session, "\n".join(out)


def test_every_campaign_file_is_listed():
    ids = {campaign_id for campaign_id, _ in list_campaign_ids()}

    assert {"leaf_before_its_copy", "weight_without_direction"} <= ids


def test_a_full_story_can_be_played_with_free_text():
    lines = [
        "помочь", "лист", "старая опись", "поздняя опись",
        "сопоставить описи", "карточка", "записать осторожно",
    ]
    session, text = _run("leaf_before_its_copy", lines)

    assert session.status == "completed"
    assert session.scene_id == "ending_careful"
    assert "[the story is over]" in text


def test_numbers_pick_buttons():
    session, text = _run("weight_without_direction", ["1"])

    assert session.scene_id == "site"
    assert "Skaz:" in text


def test_unclear_text_changes_nothing_and_asks_again():
    session, text = _run("weight_without_direction", ["абракадабра"])

    assert session.scene_id == "stones_site"
    assert "Not sure what you mean" in text


def test_quit_stops_without_finishing():
    session, text = _run("weight_without_direction", ["1", "q"])

    assert session.status != "completed"
    assert "[stopped]" in text


def test_unknown_campaign_is_reported():
    session, text = _run("no_such_campaign", [])

    assert session is None
    assert "Unknown campaign" in text
