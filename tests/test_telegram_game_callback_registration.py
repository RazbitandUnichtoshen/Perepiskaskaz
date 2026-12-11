import ast
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

MENU_ACTIONS = ("m_pause", "m_inv", "m_quests", "m_stop", "m_stop_yes", "m_stop_no")


def _registrations():
    source = (ROOT / "bot.py").read_text(encoding="utf-8")
    return re.findall(r"CallbackQueryHandler\(([^)]*handle_game_callback[^)]*)\)", source)


def test_game_callback_handler_does_not_filter_out_menu_buttons():
    calls = _registrations()
    if not calls:
        pytest.skip("CallbackQueryHandler registration is not statically detectable in bot.py")
    for call in calls:
        match = re.search(r"pattern\s*=\s*(r?[\"'][^\"']*[\"'])", call)
        if match is None:
            continue
        pattern = ast.literal_eval(match.group(1))
        for action in MENU_ACTIONS + ("choice_id",):
            assert re.search(pattern, f"tg_game:7:scene:{action}"), (pattern, action)


def test_menu_actions_use_the_same_prefix_as_scene_choices():
    router = (ROOT / "telegram_game" / "router.py").read_text(encoding="utf-8")
    assert 'callback_data = f"tg_game:{session.version}:{scene_id}:{action}"' in router
    assert 'f"tg_game:{session.version}:{scene.scene_id}:{choice.choice_id}"' in router
