from __future__ import annotations

import copy
from dataclasses import dataclass, field
from typing import Any

REQUIREMENT_TYPES = frozenset({"flag", "has_item", "knowledge", "quest_status"})


@dataclass(frozen=True)
class Choice:
    choice_id: str
    label: str
    next_scene_id: str | None = None
    terminal: bool = False
    aliases: tuple[str, ...] = ()
    skaz_reply: str = ""
    advice_resolution: str = "considered"
    effects: tuple[dict[str, Any], ...] = ()
    requires: tuple[dict[str, Any], ...] = ()


@dataclass(frozen=True)
class Scene:
    scene_id: str
    text: str
    choices: tuple[Choice, ...] = ()
    terminal: bool = False


@dataclass(frozen=True)
class Campaign:
    campaign_id: str
    title: str
    start_scene_id: str
    scenes: dict[str, Scene]
    enabled: bool = False
    source_status: str = "draft"
    initial_state: dict[str, Any] = field(default_factory=dict)

    def validate(self) -> None:
        if not self.campaign_id or len(self.campaign_id) > 100:
            raise ValueError("Invalid campaign_id")
        if not self.title.strip():
            raise ValueError("Campaign title is required")
        if self.start_scene_id not in self.scenes:
            raise ValueError("Campaign start scene does not exist")
        for key, scene in self.scenes.items():
            if key != scene.scene_id or not key:
                raise ValueError("Scene key and scene_id must match")
            seen = set()
            for choice in scene.choices:
                if not choice.choice_id or choice.choice_id in seen:
                    raise ValueError("Choice IDs must be unique within a scene")
                seen.add(choice.choice_id)
                if choice.advice_resolution not in {"accepted", "modified", "declined", "deferred", "considered"}:
                    raise ValueError("Invalid advice_resolution")
                if choice.next_scene_id is not None and choice.next_scene_id not in self.scenes:
                    raise ValueError("Choice points to an unknown scene")
                if choice.next_scene_id is None and not (choice.terminal or scene.terminal):
                    raise ValueError("A choice without a next scene must end the scene/campaign")
                for requirement in choice.requires:
                    if not isinstance(requirement, dict) or requirement.get("type") not in REQUIREMENT_TYPES:
                        raise ValueError("Invalid choice requirement")


@dataclass
class GameSession:
    player_id: int
    campaign_id: str
    status: str
    scene_id: str
    state: dict[str, Any] = field(default_factory=dict)
    version: int = 0

    @classmethod
    def new(cls, player_id: int, campaign: Campaign, allow_unpublished: bool = False) -> "GameSession":
        campaign.validate()
        if not campaign.enabled and not allow_unpublished:
            raise ValueError("Campaign is not published")
        player_id = int(player_id)
        if player_id <= 0:
            raise ValueError("player_id must be a positive Telegram user ID")
        return cls(
            player_id=player_id,
            campaign_id=campaign.campaign_id,
            status="active",
            scene_id=campaign.start_scene_id,
            state={
                "inventory": {},
                "quests": {},
                "knowledge": [],
                "relationships": {},
                "threads": [],
                "flags": {},
                **copy.deepcopy(campaign.initial_state),
            },
            version=0,
        )
