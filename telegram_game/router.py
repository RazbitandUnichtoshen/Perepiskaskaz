from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable

from telegram import InlineKeyboardButton, InlineKeyboardMarkup

from storage import connect

from .content import get_campaign
from .engine import GameActionError, apply_choice, available_choices, resolve_free_text
from .models import Campaign, GameSession, Scene
from .repository import (
    change_session_status,
    commit_turn,
    create_session,
    load_active_session,
    load_session,
)
from .session_lookup import abandon_session, load_current_session, load_latest_session

log = logging.getLogger("chronicle.telegram_game")
CAMPAIGN_ID = "unaddressed_letter"
FreeTextInterpreter = Callable[
    [str, Campaign, Scene, GameSession],
    Awaitable[dict[str, Any] | None],
]


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _private_identity(update):
    chat = update.effective_chat
    user = update.effective_user
    if not chat or not user or user.is_bot or chat.type != "private":
        return None
    return int(user.id)


def _requested_campaign_id(context) -> str | None:
    args = getattr(context, "args", None) or []
    if not args:
        return None
    value = str(args[0]).strip().lower()[:100]
    return value or None


def _keyboard(session: GameSession, scene: Scene) -> InlineKeyboardMarkup | None:
    choices = available_choices(scene, session.state)
    if not choices:
        return None
    rows = []
    for choice in choices:
        callback_data = (
            f"tg_game:{session.version}:{scene.scene_id}:{choice.choice_id}"
        )
        if len(callback_data.encode("utf-8")) > 64:
            raise ValueError("Telegram callback_data exceeds 64 bytes")
        rows.append([
            InlineKeyboardButton(choice.label, callback_data=callback_data)
        ])
    return InlineKeyboardMarkup(rows)


MENU_PREFIX = "m_"


def _menu_button(label: str, session: GameSession, scene_id: str, action: str) -> InlineKeyboardButton:
    callback_data = f"tg_game:{session.version}:{scene_id}:{action}"
    if len(callback_data.encode("utf-8")) > 64:
        raise ValueError("Telegram callback_data exceeds 64 bytes")
    return InlineKeyboardButton(label, callback_data=callback_data)


def _scene_markup(session: GameSession, scene: Scene) -> InlineKeyboardMarkup | None:
    """Scene choices plus a fixed service menu. Scenes without choices stay without buttons."""
    base = _keyboard(session, scene)
    if base is None:
        return None
    menu = [
        [
            _menu_button("⏸ Пауза", session, scene.scene_id, "m_pause"),
            _menu_button("🎒 Вещи", session, scene.scene_id, "m_inv"),
            _menu_button("📜 Дела", session, scene.scene_id, "m_quests"),
        ],
        [_menu_button("⛔ Оставить историю", session, scene.scene_id, "m_stop")],
    ]
    return InlineKeyboardMarkup(list(base.inline_keyboard) + menu)


async def _send_scene(message, session: GameSession, campaign: Campaign, scene: Scene, prefix: str = ""):
    text = "\n\n".join(part for part in (prefix.strip(), scene.text.strip()) if part)
    await message.reply_text(text, reply_markup=_scene_markup(session, scene))


def _load_campaign_session(player_id: int, campaign_id: str | None = None):
    with connect() as connection:
        if campaign_id:
            session = load_session(connection, player_id, campaign_id)
        else:
            session = load_current_session(connection, player_id)
    if session is None:
        return None, None
    campaign = get_campaign(session.campaign_id, include_disabled=True)
    return session, campaign


STOP_WORDS = {"stop", "стоп"}


async def _stop_game(update, player_id: int):
    message = update.effective_message
    with connect() as connection:
        session = load_current_session(connection, player_id)
        if session is None:
            result = "missing"
        else:
            result = abandon_session(connection, session, update.update_id, _now())
    if result == "committed":
        await message.reply_text(
            "Хорошо, оставляем эту историю. Я ничего не стираю, но к ней мы уже не вернёмся. Когда захочешь новую, напиши /play и её название."
        )
    elif result == "missing":
        await message.reply_text("Сейчас у нас нет незаконченной истории.")
    elif result != "duplicate":
        await message.reply_text("Не получилось надёжно остановить историю. Прежнее состояние не тронуто.")


async def start_game(update, context, allow_draft: bool = False):
    player_id = _private_identity(update)
    message = update.effective_message
    if player_id is None:
        if message:
            await message.reply_text("Эта история открывается только в личной переписке со мной.")
        return

    requested = _requested_campaign_id(context)
    if requested in STOP_WORDS:
        await _stop_game(update, player_id)
        return
    with connect() as connection:
        current = load_current_session(connection, player_id)
        campaign_id = requested or (current.campaign_id if current else CAMPAIGN_ID)
        blocked = current is not None and current.campaign_id != campaign_id
        existing = None if blocked else load_session(connection, player_id, campaign_id)

    if blocked:
        await message.reply_text("У нас уже идёт другая история. Сначала доведём её до конца, потом откроем новую.")
        return

    if existing is not None:
        campaign = get_campaign(campaign_id, include_disabled=True)
    else:
        campaign = get_campaign(campaign_id, include_disabled=allow_draft)

    if campaign is None:
        await message.reply_text("Эта история ещё готовится. Я пока не открыл её для игры.")
        return

    if existing is None:
        with connect() as connection:
            session, created = create_session(
                connection,
                player_id,
                campaign,
                _now(),
                allow_unpublished=allow_draft,
            )
    else:
        session, created = existing, False

    if session.status == "paused":
        await message.reply_text("Мы остановились на прежнем месте. Напиши /resume, и продолжим.")
        return
    if session.status in {"completed", "abandoned"}:
        await message.reply_text("Эта история уже завершена. Я не стану стирать её следы ради нового начала.")
        return

    scene = campaign.scenes.get(session.scene_id)
    if scene is None:
        log.error("Game session points to missing scene: campaign=%s scene=%s", campaign.campaign_id, session.scene_id)
        await message.reply_text("Я потерял нить этой истории. Сохранение не трогаю; попробуем восстановить его отдельно.")
        return

    prefix = "" if created else "Я всё ещё здесь. Мы остановились вот на чём:"
    await _send_scene(message, session, campaign, scene, prefix=prefix)


async def _apply_and_deliver(message, update_id: int, campaign: Campaign, session: GameSession, choice_id: str):
    try:
        turn = apply_choice(campaign, session, choice_id)
    except GameActionError as error:
        log.info("Rejected game action: %s", str(error))
        await message.reply_text("Такого действия сейчас нет. Посмотри на варианты ещё раз.")
        return "rejected"

    with connect() as connection:
        status = commit_turn(
            connection,
            turn.session,
            expected_version=session.version,
            update_id=update_id,
            event=turn.event,
            created_at=_now(),
        )

    if status == "duplicate":
        return status
    if status == "conflict":
        await message.reply_text("Похоже, история уже сдвинулась на шаг. Я не стал повторять действие.")
        return status
    if status != "committed":
        await message.reply_text("Не получилось надёжно сохранить этот шаг. Я оставил прежнее состояние.")
        return status

    next_scene = turn.scene
    if next_scene is None:
        response = turn.event.get("skaz_reply") or "Я принял решение."
        await message.reply_text(response)
        return status

    await _send_scene(
        message,
        turn.session,
        campaign,
        next_scene,
        prefix=turn.event.get("skaz_reply") or "",
    )
    return status


async def _drop_keyboard(query):
    try:
        await query.edit_message_reply_markup(reply_markup=None)
    except Exception:
        log.debug("Could not remove game keyboard", exc_info=True)


async def _handle_menu_callback(update, context, query, session, version: int, scene_id: str, action: str):
    if action == "m_inv":
        await query.answer()
        await inventory_report(update, context)
    elif action == "m_quests":
        await query.answer()
        await quest_report(update, context)
    elif action == "m_pause":
        await query.answer()
        await _drop_keyboard(query)
        await pause_game(update, context)
    elif action == "m_stop":
        await query.answer()
        if session is None or session.status not in {"active", "paused"}:
            await query.message.reply_text("Сейчас у нас нет незаконченной истории.")
            return
        confirm = InlineKeyboardMarkup([[
            _menu_button("Да, оставить", session, scene_id, "m_stop_yes"),
            _menu_button("Нет, продолжим", session, scene_id, "m_stop_no"),
        ]])
        await query.message.reply_text(
            "Точно оставить эту историю? Ничего не сотрётся, но вернуться к ней уже не получится.",
            reply_markup=confirm,
        )
    elif action == "m_stop_yes":
        if session is None or session.version != version or session.scene_id != scene_id:
            await query.answer("Этот выбор уже устарел.", show_alert=True)
            return
        await query.answer()
        await _drop_keyboard(query)
        await _stop_game(update, session.player_id)
    elif action == "m_stop_no":
        await query.answer()
        await _drop_keyboard(query)
        await query.message.reply_text("Хорошо, продолжаем.")
    else:
        await query.answer()


async def handle_game_callback(update, context):
    query = update.callback_query
    if query is None:
        return
    player_id = _private_identity(update)
    if player_id is None:
        await query.answer("Играть можно только в личном чате.", show_alert=True)
        return

    parts = (query.data or "").split(":", 3)
    if len(parts) != 4 or parts[0] != "tg_game":
        await query.answer()
        return
    try:
        version = int(parts[1])
    except ValueError:
        await query.answer("Кнопка повреждена. Напиши /play, чтобы открыть текущую сцену.", show_alert=True)
        return
    scene_id, choice_id = parts[2], parts[3]

    if choice_id.startswith(MENU_PREFIX):
        with connect() as connection:
            current = load_latest_session(connection, player_id)
        await _handle_menu_callback(update, context, query, current, version, scene_id, choice_id)
        return

    with connect() as connection:
        session = load_latest_session(connection, player_id)
    campaign = get_campaign(session.campaign_id, include_disabled=True) if session else None
    if session is None or campaign is None:
        await query.answer("Эта история не найдена.", show_alert=True)
        return
    if session.status != "active":
        await query.answer("История сейчас на паузе. Напиши /resume.", show_alert=True)
        return
    if session.version != version or session.scene_id != scene_id:
        await query.answer("Этот выбор уже устарел. Я покажу, где мы сейчас.", show_alert=True)
        current_scene = campaign.scenes.get(session.scene_id)
        if current_scene:
            await _send_scene(query.message, session, campaign, current_scene)
        return

    await query.answer()
    try:
        await query.edit_message_reply_markup(reply_markup=None)
    except Exception:
        log.debug("Could not remove previous game keyboard", exc_info=True)
    await _apply_and_deliver(query.message, update.update_id, campaign, session, choice_id)


async def handle_active_game_message(
    update,
    context,
    text: str,
    interpret_free_text: FreeTextInterpreter | None = None,
) -> bool:
    player_id = _private_identity(update)
    message = update.effective_message
    if player_id is None or message is None:
        return False

    with connect() as connection:
        session = load_active_session(connection, player_id)
    if session is None:
        return False
    campaign = get_campaign(session.campaign_id, include_disabled=True)
    if campaign is None:
        await message.reply_text("Я помню, что мы начали историю, но её сценарий сейчас недоступен. Я не буду ничего додумывать.")
        return True
    scene = campaign.scenes.get(session.scene_id)
    if scene is None:
        await message.reply_text("Я потерял нить текущей сцены. Сохранение осталось нетронутым.")
        return True

    visible = available_choices(scene, session.state)
    resolution, choice_id = resolve_free_text(scene, text, session.state)
    if resolution != "matched" and interpret_free_text is not None:
        try:
            interpreted = await interpret_free_text(text[:1200], campaign, scene, session)
        except Exception as error:
            log.warning("Game free-text interpretation unavailable: %s", type(error).__name__)
            interpreted = None
        if isinstance(interpreted, dict):
            if interpreted.get("kind") == "choice":
                candidate = str(interpreted.get("choice_id") or "")
                if any(choice.choice_id == candidate for choice in visible):
                    resolution, choice_id = "matched", candidate
            elif interpreted.get("kind") == "clarify":
                reply = str(interpreted.get("reply") or "").strip()
                if reply:
                    await message.reply_text(reply[:900], reply_markup=_scene_markup(session, scene))
                    return True

    if resolution == "matched" and choice_id:
        await _apply_and_deliver(message, update.update_id, campaign, session, choice_id)
        return True

    options = "\n".join(f"— {choice.label}" for choice in visible)
    await message.reply_text(
        "Я понял, что ты предлагаешь свой ход, но пока не хочу угадывать за тебя. "
        "Скажи чуть точнее или выбери направление:\n" + options,
        reply_markup=_scene_markup(session, scene),
    )
    return True


async def pause_game(update, context, reply_text: str | None = None):
    player_id = _private_identity(update)
    message = update.effective_message
    if player_id is None:
        if message:
            await message.reply_text("Игровая история доступна только в личной переписке.")
        return
    with connect() as connection:
        session = load_current_session(connection, player_id)
        if session is None:
            result = "missing" if load_latest_session(connection, player_id) is None else "closed"
        else:
            result = change_session_status(
                connection, session, "paused", update.update_id, _now()
            )
    if result == "committed":
        await message.reply_text(reply_text or "Хорошо, отложим это. Я запомню, где мы остановились.")
    elif result == "missing":
        await message.reply_text("Мы ещё не начинали историю. Напиши /play.")
    elif result == "closed":
        await message.reply_text("Эта история уже завершена.")
    else:
        await message.reply_text("Мы уже отложили эту историю. Когда захочешь — напиши /resume.")


async def resume_game(update, context):
    player_id = _private_identity(update)
    message = update.effective_message
    if player_id is None:
        if message:
            await message.reply_text("Игровая история доступна только в личной переписке.")
        return
    with connect() as connection:
        session = load_current_session(connection, player_id)
        if session is None:
            result = "missing" if load_latest_session(connection, player_id) is None else "closed"
        else:
            result = change_session_status(
                connection, session, "active", update.update_id, _now()
            )
    if result == "missing":
        await message.reply_text("Мы ещё не начинали историю. Напиши /play.")
        return
    if result == "closed":
        await message.reply_text("Эта история уже завершена.")
        return
    session, campaign = _load_campaign_session(player_id)
    if campaign is None or session is None:
        await message.reply_text("Я не смог восстановить текущую сцену. Сохранение не трогал.")
        return
    scene = campaign.scenes.get(session.scene_id)
    if scene is None:
        await message.reply_text("Текущая сцена не найдена. Сохранение не трогал.")
        return
    await _send_scene(
        message,
        session,
        campaign,
        scene,
        prefix="Я вернулся. Вот где мы остановились:",
    )


async def inventory_report(update, context):
    player_id = _private_identity(update)
    message = update.effective_message
    if player_id is None:
        if message:
            await message.reply_text("Инвентарь доступен только в личной игре.")
        return
    with connect() as connection:
        session = load_latest_session(connection, player_id)
    if session is None:
        await message.reply_text("У тебя пока нет игрового сохранения. Напиши /play.")
        return
    inventory = session.state.get("inventory", {})
    if not inventory:
        await message.reply_text("Пока у меня нет вещей, которые мы забрали бы с собой.")
        return
    lines = [f"• {item.get('name', item_id)} × {item.get('quantity', 1)}" for item_id, item in inventory.items()]
    await message.reply_text("Что у меня с собой:\n" + "\n".join(lines))


async def quest_report(update, context):
    player_id = _private_identity(update)
    message = update.effective_message
    if player_id is None:
        if message:
            await message.reply_text("Журнал дел доступен только в личной игре.")
        return
    with connect() as connection:
        session = load_latest_session(connection, player_id)
    if session is None:
        await message.reply_text("У нас пока нет игрового журнала. Напиши /play.")
        return
    quests = session.state.get("quests", {})
    if not quests:
        await message.reply_text("Пока нет незаконченных дел.")
        return
    labels = {"active": "в процессе", "completed": "завершено", "failed": "не удалось", "abandoned": "оставлено"}
    lines = [
        f"• {item.get('title', quest_id)} — {labels.get(item.get('status'), item.get('status'))}"
        for quest_id, item in quests.items()
    ]
    await message.reply_text("Наши дела:\n" + "\n".join(lines))


async def status_report(update, context):
    player_id = _private_identity(update)
    message = update.effective_message
    if player_id is None:
        if message:
            await message.reply_text("Состояние прохождения доступно только в личной игре.")
        return
    with connect() as connection:
        session = load_latest_session(connection, player_id)
    if session is None:
        await message.reply_text("Мы ещё не начинали историю. Напиши /play.")
        return
    campaign = get_campaign(session.campaign_id, include_disabled=True)
    scene = campaign.scenes.get(session.scene_id) if campaign else None
    status_labels = {"active": "идёт", "paused": "на паузе", "completed": "завершена", "abandoned": "оставлена"}
    await message.reply_text(
        f"История: {campaign.title if campaign else session.campaign_id}\n"
        f"Состояние: {status_labels.get(session.status, session.status)}\n"
        f"Текущая сцена: {scene.scene_id if scene else 'не найдена'}"
    )


def is_game_active(player_id: int) -> bool:
    try:
        with connect() as connection:
            return load_active_session(connection, int(player_id)) is not None
    except Exception:
        log.exception("Could not inspect active game session")
        return True
