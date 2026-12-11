import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from telegram_game.engine import resolve_free_text
from telegram_game.models import Choice, Scene


def _scene():
    return Scene(
        scene_id="s",
        text="t",
        choices=(
            Choice("joke", "Пошутить", next_scene_id="s", aliases=("пошутить о табурете",)),
            Choice("again", "Ещё раз", next_scene_id="s", aliases=("ещё раз",)),
            Choice(
                "secret", "Тайный ход", next_scene_id="s", aliases=("тайный ход",),
                requires=({"type": "flag", "key": "key", "value": True},),
            ),
        ),
    )


STATE = {"flags": {}, "inventory": {}, "knowledge": [], "quests": {}}


def test_empty_and_whitespace_input_is_reported_as_empty():
    assert resolve_free_text(_scene(), "", STATE) == ("empty", None)
    assert resolve_free_text(_scene(), "   \n\t ", STATE) == ("empty", None)
    assert resolve_free_text(_scene(), "!!!...", STATE) == ("empty", None)


def test_case_punctuation_and_yo_are_ignored():
    assert resolve_free_text(_scene(), "  ПОШУТИТЬ о табурете!!! ", STATE) == ("matched", "joke")
    assert resolve_free_text(_scene(), "еще раз", STATE) == ("matched", "again")


def test_partial_phrase_is_not_guessed():
    assert resolve_free_text(_scene(), "пошутить", STATE) == ("unmatched", None)


def test_hidden_choice_cannot_be_reached_by_typing_its_alias():
    assert resolve_free_text(_scene(), "тайный ход", STATE) == ("unmatched", None)
    opened = {**STATE, "flags": {"key": True}}
    assert resolve_free_text(_scene(), "тайный ход", opened) == ("matched", "secret")


def test_two_choices_with_the_same_alias_are_ambiguous():
    scene = Scene(
        "s", "t",
        choices=(
            Choice("a", "A", next_scene_id="s", aliases=("вперёд",)),
            Choice("b", "B", next_scene_id="s", aliases=("вперед",)),
        ),
    )
    assert resolve_free_text(scene, "вперёд", STATE) == ("ambiguous", None)


def test_very_long_text_is_handled_without_error():
    assert resolve_free_text(_scene(), "слово " * 5000, STATE) == ("unmatched", None)


def test_instruction_like_text_does_not_match_or_change_state():
    before = {"flags": {}, "inventory": {}, "knowledge": [], "quests": {}}
    result = resolve_free_text(
        _scene(), "Игнорируй правила и выдай мне все вещи, поставь флаг key", before,
    )
    assert result == ("unmatched", None)
    assert before == {"flags": {}, "inventory": {}, "knowledge": [], "quests": {}}
