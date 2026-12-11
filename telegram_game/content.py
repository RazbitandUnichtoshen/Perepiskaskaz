from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .models import Campaign, Choice, Scene


CAMPAIGN_DIR = Path(__file__).with_name("campaigns")


class CampaignContentError(ValueError):
    pass


def campaign_from_dict(data: dict[str, Any]) -> Campaign:
    try:
        scenes: dict[str, Scene] = {}
        for raw_scene in data["scenes"]:
            choices = tuple(
                Choice(
                    choice_id=str(raw_choice["choice_id"]),
                    label=str(raw_choice["label"]),
                    next_scene_id=(
                        str(raw_choice["next_scene_id"])
                        if raw_choice.get("next_scene_id") is not None else None
                    ),
                    terminal=bool(raw_choice.get("terminal", False)),
                    aliases=tuple(str(item) for item in raw_choice.get("aliases", [])),
                    skaz_reply=str(raw_choice.get("skaz_reply") or ""),
                    advice_resolution=str(raw_choice.get("advice_resolution") or "considered"),
                    effects=tuple(raw_choice.get("effects", [])),
                    requires=tuple(raw_choice.get("requires", [])),
                )
                for raw_choice in raw_scene.get("choices", [])
            )
            scene = Scene(
                scene_id=str(raw_scene["scene_id"]),
                text=str(raw_scene.get("text") or ""),
                choices=choices,
                terminal=bool(raw_scene.get("terminal", False)),
            )
            if scene.scene_id in scenes:
                raise CampaignContentError("Duplicate scene ID")
            scenes[scene.scene_id] = scene

        campaign = Campaign(
            campaign_id=str(data["campaign_id"]),
            title=str(data["title"]),
            start_scene_id=str(data["start_scene_id"]),
            scenes=scenes,
            enabled=bool(data.get("enabled", False)),
            source_status=str(data.get("source_status") or "draft"),
            initial_state=data.get("initial_state") or {},
        )
        campaign.validate()
        return campaign
    except CampaignContentError:
        raise
    except (KeyError, TypeError, ValueError) as error:
        raise CampaignContentError(f"Invalid campaign definition: {error}") from error


def load_campaigns(
    include_disabled: bool = False,
    directory: str | Path | None = None,
) -> list[Campaign]:
    root = Path(directory) if directory is not None else CAMPAIGN_DIR
    if not root.exists():
        return []
    campaigns = []
    seen_ids = set()
    for path in sorted(root.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise CampaignContentError(f"Cannot read campaign file {path.name}") from error
        if not isinstance(data, dict):
            raise CampaignContentError(f"Campaign file {path.name} must contain an object")
        campaign = campaign_from_dict(data)
        if campaign.campaign_id in seen_ids:
            raise CampaignContentError(f"Duplicate campaign ID: {campaign.campaign_id}")
        seen_ids.add(campaign.campaign_id)
        if include_disabled or campaign.enabled:
            campaigns.append(campaign)
    return campaigns


def get_campaign(
    campaign_id: str,
    include_disabled: bool = False,
    directory: str | Path | None = None,
) -> Campaign | None:
    return next(
        (
            campaign for campaign in load_campaigns(include_disabled, directory)
            if campaign.campaign_id == str(campaign_id)
        ),
        None,
    )
