"""Offline terminal player for telegram_game campaigns.

Runs a story through the same engine the Telegram router uses, without the
network, the bot token or any AI. Usage:

    python telegram_game/play_cli.py --list
    python telegram_game/play_cli.py weight_without_direction

Type a number to pick a button, or type a phrase to use free text.
Type q to stop. The progress lives only in memory.
"""
import argparse
import json
import sys
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from telegram_game.content import get_campaign
from telegram_game.engine import (
    GameActionError,
    apply_choice,
    available_choices,
    resolve_free_text,
)
from telegram_game.models import GameSession

CAMPAIGNS_DIR = Path(__file__).resolve().parent / "campaigns"
QUIT_WORDS = {"q", "quit", "exit", "выход"}


def list_campaign_ids():
    ids = []
    for path in sorted(CAMPAIGNS_DIR.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        ids.append((data["campaign_id"], data.get("title", "")))
    return ids


def play(campaign_id, input_fn=input, output_fn=print, player_id=1):
    campaign = get_campaign(campaign_id, include_disabled=True)
    if campaign is None:
        output_fn(f"Unknown campaign: {campaign_id}")
        return None
    campaign = replace(campaign, enabled=True)
    session = GameSession.new(player_id, campaign)

    while True:
        scene = campaign.scenes[session.scene_id]
        output_fn("")
        output_fn(scene.text)
        if scene.terminal or session.status == "completed":
            output_fn("")
            output_fn("[the story is over]")
            return session

        choices = available_choices(scene, session.state)
        for number, choice in enumerate(choices, start=1):
            output_fn(f"  {number}. {choice.label}")

        choice_id = None
        while choice_id is None:
            try:
                raw = input_fn("> ").strip()
            except EOFError:
                return session
            if raw.lower() in QUIT_WORDS:
                output_fn("[stopped]")
                return session
            if raw.isdigit() and 1 <= int(raw) <= len(choices):
                choice_id = choices[int(raw) - 1].choice_id
                continue
            status, matched = resolve_free_text(scene, raw, session.state)
            if status == "matched":
                choice_id = matched
            else:
                output_fn("Not sure what you mean. Pick a number or rephrase.")

        picked = next(c for c in scene.choices if c.choice_id == choice_id)
        try:
            session = apply_choice(campaign, session, choice_id).session
        except GameActionError as error:
            output_fn(f"Not possible now: {error}")
            continue
        output_fn("")
        output_fn(f"Skaz: {picked.skaz_reply}")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Play a telegram_game campaign offline")
    parser.add_argument("campaign_id", nargs="?")
    parser.add_argument("--list", action="store_true", help="list campaign ids")
    args = parser.parse_args(argv)
    if args.list or not args.campaign_id:
        for campaign_id, title in list_campaign_ids():
            print(f"{campaign_id}  {title}")
        return 0
    return 0 if play(args.campaign_id) is not None else 1


if __name__ == "__main__":
    raise SystemExit(main())
