"""Persistent acquaintances for Telegram Skaz, including cautious canon encounters."""
import hashlib

from storage import (
    get_skaz_npc_relationships,
    get_skaz_npc_history,
    get_skaz_npc_encounter,
    record_skaz_npc_encounter,
    create_skaz_npc_event,
    get_skaz_npc_events,
    get_skaz_npc_promises,
    get_skaz_npc_deeds,
    get_skaz_npc_debts,
    get_skaz_npc_last_event_day,
    expire_skaz_npc_events,
    get_skaz_npc_event,
    has_skaz_npc_event,
    create_skaz_npc_meeting,
    decline_skaz_npc_meeting,
    get_skaz_npc_meetings,
    advance_skaz_npc_meetings,
)

# Original residents belong only to the Telegram side story. Mara is different:
# she is a canonical person from the books, so her facts and whereabouts must
# never be improvised beyond what the primary lore confirms.
NPCS = {
    "rem": {
        "name": "Рем", "role": "переплётчик у Нижнего края",
        "home": "Нижний край",
        "personality": "ворчливый, аккуратный, не любит мокрую бумагу",
        "detail": "может починить переплёт и знает толк в старых бумагах",
        "canonical": False,
    },
    "tirsa": {
        "name": "Тирса", "role": "торговка горячим настоем у Соляного ряда",
        "home": "Соляной ряд",
        "personality": "разговорчивая, наблюдательная, любит приукрасить слух",
        "detail": "обменивает новости на истории и редко рассказывает их совсем одинаково",
        "canonical": False,
    },
    "vel": {
        "name": "Вель", "role": "ночной сторож возле складов",
        "home": "склады Нижнего края",
        "personality": "молчаливый, внимательный, не любит лишних вопросов",
        "detail": "замечает тех, кто ходит по городу после закрытия лавок",
        "canonical": False,
    },
    "lior": {
        "name": "Лиор", "role": "возчик с Серого тракта",
        "home": "Серый тракт",
        "personality": "неторопливый, практичный, охотно торгуется",
        "detail": "меняет дорожные новости на горячую еду",
        "canonical": False,
    },
    "mara": {
        "name": "Мара", "role": "жена Гарта",
        "home": "Кагалот — дальнейшее местонахождение не установлено",
        "personality": "не приписывай ей характер, не подтверждённый книжными материалами",
        "detail": "канонический персонаж. Гарт умер после возвращения из Топей; дальнейшая судьба и занятия Мары не установлены. Не выдумывай их и не связывай её с постоялым двором в Долгом Броде.",
        "canonical": True,
    },
    "ennek": {
        "name": "Эннек", "role": "лодочник из Тихой Заводи",
        "home": "Тихая Заводь",
        "personality": "задумчивый, суеверный, любит речные байки",
        "detail": "утверждает, что река иногда приносит вещи раньше людей",
        "canonical": False,
    },
    "leven": {
        "name": "Левен", "role": "мастер по ремонту мебели и бытовых вещей",
        "home": "улица Кривых Крыш",
        "personality": "терпеливый к вещам, прямой, иногда упрямый; не любит пустых обещаний",
        "detail": "чинит табуреты, ящики, ручки и ставни; у него есть собственные дела и границы",
        "canonical": False,
    },
    "kel": {
        "name": "Кел", "role": "житель Кагалота, знакомый с мастерскими и инструментами",
        "home": "Кагалот",
        "personality": "практичный, уверенный в своих догадках, способен признать ошибку",
        "detail": "предположил, что старый ключ может подходить к инструментальному шкафу",
        "canonical": False,
    },
    "vesta": {
        "name": "Веста", "role": "жительница Кагалота, помнит старые бирки и вывески",
        "home": "Кагалот",
        "personality": "наблюдательная, осторожная в утверждениях, иногда вспоминает детали не сразу",
        "detail": "узнала похожую бирку на ключе, но не уверена в его происхождении",
        "canonical": False,
    },
    "olven": {
        "name": "Олвен", "role": "переплётчик и хранитель старых рабочих записей",
        "home": "Кагалот",
        "personality": "методичный, терпеливый, не бросает текущие заказы без причины",
        "detail": "может проверить старые записи и предположить назначение ящика",
        "canonical": False,
    },
    "rada": {
        "name": "Рада", "role": "жительница Кагалота, помогает проверять бытовые версии",
        "home": "Кагалот",
        "personality": "практичная, уважает чужие границы и правила доступа",
        "detail": "не хочет превращать мастерскую в место хранения чужих вещей",
        "canonical": False,
    },
    "marten": {
        "name": "Мартен", "role": "бывший помощник вывесочника",
        "home": "Кагалот",
        "personality": "неловкий, не любит признавать забывчивость, не пытается обмануть окружающих",
        "detail": "нашёл старый ключ при разборе рабочего места и забыл, откуда он",
        "canonical": False,
    },
}


NPC_ROUTINES = {
 "rem": (
  ("перебирает книги и проверяет, не повело ли переплёты от сырости","переплётная у Нижнего края"),
  ("ходит за клеем, нитями и плотной бумагой","Малая Скобяная"),
  ("чинит старый переплёт и ворчит на торопливого заказчика","переплётная у Нижнего края"),
  ("сортирует обрезки кожи и бумаги","переплётная у Нижнего края"),
  ("закрывает мелкие заказы и сверяет записи покупателей","переплётная у Нижнего края"),
  ("выбирается на рынок за припасами и новостями","Соляной ряд"),
 ),
 "tirsa": (
  ("торгует горячим настоем и выслушивает утренние новости","Соляной ряд"),
  ("пополняет запасы трав и сушёных ягод","Малая Скобяная"),
  ("спорит с поставщиком о цене","Соляной ряд"),
  ("обменивается новостями с соседними торговцами","Соляной ряд"),
  ("готовит новую смесь для настоя","свой двор у Соляного ряда"),
  ("торгует до позднего часа","Соляной ряд"),
 ),
 "vel": (
  ("обходит складские двери и проверяет запоры","склады Нижнего края"),
  ("принимает смену и сверяет, всё ли на месте","склады Нижнего края"),
  ("чинит фонарь и проверяет масло для обхода","караульное помещение у складов"),
  ("наблюдает за поздними телегами","склады Нижнего края"),
  ("проверяет следы у задней стены","задний проход складов"),
  ("отсыпается после ночного дежурства","комната сторожа у складов"),
 ),
 "lior": (
  ("ведёт телегу по Серому тракту и берёт попутный груз","Серый тракт"),
  ("даёт лошади передышку у дорожного навеса","привал на Сером тракте"),
  ("проверяет колёса и упряжь","дорожный двор у Долгого Брода"),
  ("торгуется за овёс и чинит ремень","Долгий Брод"),
  ("возвращается с короткого рейса","Серый тракт"),
  ("ищет попутчиков на следующий отрезок пути","у Соляных ворот"),
 ),
 "ennek": (
  ("проверяет швартовы и осматривает днище лодки","пристань Тихой Заводи"),
  ("перевозит небольшие грузы через тихую воду","переправа Тихой Заводи"),
  ("чинит сети и перебирает речные снасти","лодочный сарай Тихой Заводи"),
  ("сверяет уровень воды и береговые колья","берег Тихой Заводи"),
  ("разгружает ящики","пристань Тихой Заводи"),
  ("слушает течение и присматривает за снастями","пристань Тихой Заводи"),
 ),
}


def _routine_for_npc(npc_id, day_index):
    """Return one deterministic routine for an original Telegram-side resident."""
    schedule = NPC_ROUTINES.get(npc_id)
    if not schedule:
        return None
    activity, place = schedule[
        (int(day_index) + _pick(npc_id, "routine-offset", len(schedule))) % len(schedule)
    ]
    return {
        "npc_id": npc_id,
        "activity": activity,
        "place": place,
        "day_index": int(day_index),
    }


def _daily_routines(day_index, relationships):
    """Stable daily routines for acquaintances; never invent canon character whereabouts."""
    result = []
    for relationship in relationships:
        npc_id = relationship.get("npc_id")
        routine = _routine_for_npc(npc_id, day_index)
        if not routine:
            continue
        routine["npc_name"] = relationship["npc_name"]
        result.append(routine)
    return result


SCENES = (
    "перекинулись парой слов и обменялись местными новостями",
    "вместе переждали непогоду под одним навесом",
    "обсудили странную находку, но пока не решили, что она означает",
    "помогли друг другу с небольшим делом",
    "встретились мельком; разговор вышел коротким, но доброжелательным",
    "разошлись после небольшого спора, не поссорившись всерьёз",
)


# A resident can only meet Skaz when their current routine places them in the
# same represented district/route. These are deliberately conservative
# translations from routine names to the world map in world.py.
ROUTINE_MEETING_AREAS = {
    "переплётная у Нижнего края": {
        "чердак старого дома в Нижнем крае", "Соляной ряд",
        "улица Скорняков", "таверна «Пинта»", "Малая Скобяная",
    },
    "Малая Скобяная": {
        "Малая Скобяная", "Соляной ряд", "таверна «Пинта»",
    },
    "Соляной ряд": {
        "Соляной ряд", "Малая Скобяная", "чердак старого дома в Нижнем крае",
        "таверна «Пинта»",
    },
    "свой двор у Соляного ряда": {
        "Соляной ряд", "Малая Скобяная", "чердак старого дома в Нижнем крае",
    },
    "склады Нижнего края": {
        "чердак старого дома в Нижнем крае", "Соляной ряд", "улица Скорняков",
    },
    "караульное помещение у складов": {
        "чердак старого дома в Нижнем крае", "Соляной ряд", "улица Скорняков",
    },
    "задний проход складов": {
        "чердак старого дома в Нижнем крае", "Соляной ряд", "улица Скорняков",
    },
    "Серый тракт": {"Серый тракт", "Соляные ворота", "Долгий Брод"},
    "привал на Сером тракте": {"Серый тракт", "Соляные ворота", "Долгий Брод"},
    "дорожный двор у Долгого Брода": {"Долгий Брод", "Серый тракт"},
    "Долгий Брод": {"Долгий Брод", "Серый тракт"},
    "у Соляных ворот": {"Соляные ворота", "Серый тракт"},
    "пристань Тихой Заводи": {"Тихая Заводь", "Мерев"},
    "переправа Тихой Заводи": {"Тихая Заводь", "Мерев"},
    "лодочный сарай Тихой Заводи": {"Тихая Заводь"},
    "берег Тихой Заводи": {"Тихая Заводь", "Мерев"},
}


def _pick(seed, label, size):
    digest = hashlib.sha256(f"{seed}:{label}".encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "big") % size


def _scene_options_for_context(location=None, weather=None, trust=0):
    """Return only scenes supported by today's place, weather and relationship."""
    options = list(SCENES)
    weather_scene = "вместе переждали непогоду под одним навесом"
    if weather is not None:
        weather_text = str(weather).casefold()
        bad_weather = any(word in weather_text for word in (
            "дожд", "лив", "гроз", "снег", "метел", "ветер", "бур", "туман", "мороз",
        ))
        if not bad_weather and weather_scene in options:
            options.remove(weather_scene)

    if int(trust or 0) <= -2:
        for scene in (
            "помогли друг другу с небольшим делом",
            "встретились мельком; разговор вышел коротким, но доброжелательным",
        ):
            if scene in options:
                options.remove(scene)

    place = str(location or "").casefold()
    local_scene = None
    if "таверн" in place or "пинт" in place:
        local_scene = "обменялись новостями у стойки, пока в зале шумели посетители"
    elif any(word in place for word in ("ряд", "рын", "скобян")):
        local_scene = "перебросились словами среди торгового шума; разговор то и дело прерывали покупатели"
    elif any(word in place for word in ("завод", "пристан", "берег", "мерев", "переправ")):
        local_scene = "поговорили у воды, перекрикивая плеск у берега"
    elif any(word in place for word in ("тракт", "брод", "ворот")):
        local_scene = "коротко поговорили у дороги, пропуская гружёную телегу"
    if local_scene:
        options.append(local_scene)
    return options or list(SCENES)


def _scene_for_npc(npc_id, day_index, location=None, weather=None, trust=0):
    """Choose a reproducible contextual scene without repeating the last three."""
    options = _scene_options_for_context(location, weather, trust)
    recent = {
        item["scene"] for item in get_skaz_npc_history(npc_id, 3)
        if item.get("scene")
    }
    available = [scene for scene in options if scene not in recent] or options
    seed = f"{npc_id}:{int(day_index)}:{location or ''}:{weather or ''}:{int(trust or 0)}"
    return available[_pick(seed, "scene", len(available))]


def available_npcs(snapshot, routines=None):
    """Return only non-canonical acquaintances plausibly near Skaz today.

    A routine is not proof of an encounter: it only constrains where one could
    happen. Canon characters remain excluded from generic random scenes.
    """
    day = int(snapshot.get("day_index", 0))
    if routines is None:
        routines = _daily_routines(day, get_skaz_npc_relationships())
    routine_by_npc = {item["npc_id"]: item for item in routines}
    location = str(snapshot.get("location", ""))
    candidates = []
    for npc_id, npc in NPCS.items():
        if npc.get("canonical"):
            continue
        # A first meeting must be possible before a relationship exists. In
        # that case derive the resident's routine from the same stable schedule.
        routine = routine_by_npc.get(npc_id) or _routine_for_npc(npc_id, day)
        if routine and location in ROUTINE_MEETING_AREAS.get(routine["place"], set()):
            candidates.append(npc_id)
    return sorted(candidates)


def _initiative_options(npc_id, trust, meeting_location='', allow_meeting=True):
    """Character-specific actions; negative trust narrows what a resident shares."""
    options = {
        "rem": [
            ("meeting", "Рем хочет встретиться", f"Рем сам разыскивал Сказа и предлагает увидеться завтра в месте «{meeting_location}». Он будет ждать там до двух дней, если Сказ согласится."),
            ("message", "Записка Рема: старая бумага", "Рем оставил записку ровным, почти чертёжным почерком: «Попался лист с водяной меткой. Бумага старая, а знак мне незнаком. Если заглянешь — покажу. Только руками за край, не за середину». "),
            ("request", "Просьба Рема", "Рем просит отнести небольшой свёрток в мастерскую на Нижнем крае. «Там ничего сложного, — передал он, — только не мни бумагу. И не клади рядом с мокрым». Сам он не хочет бросать переплётную."),
            ("offer", "Предложение Рема", "Рем готов починить небольшую книгу или переплёт со скидкой, если Сказ принесёт подходящую нить. Это лишь предложение."),
        ],
        "tirsa": [
            ("meeting", "Тирса зовёт на встречу", f"Тирса разузнала, где недавно видели Сказа, и предлагает поговорить завтра в месте «{meeting_location}». Она обещает приберечь новость и подождать до двух дней."),
            ("rumor", "Слух от Тирсы", "От Тирсы пришёл слух с Соляного ряда: кто-то расспрашивал о старых дорогах. Она пересказала его с таким видом, будто там уже половина города замешана, но сама признаёт: пока это всего лишь разговоры."),
            ("message", "Тирса зовёт на разговор", "Тирса передала: «Есть у меня одна новость, да просто так её не раздают. Приходи — поставлю настой, а ты расскажешь что-нибудь, чего я ещё не слышала»."),
            ("offer", "Обмен Тирсы", "Тирса предлагает обменять кружку горячего настоя на историю о дороге или странном месте. Решать Сказу."),
        ],
        "vel": [
            ("meeting", "Вель ищет Сказа", f"Вель оставил знак, что хотел бы переговорить со Сказом завтра в месте «{meeting_location}». Он будет ждать там не более двух дней."),
            ("message", "Записка Веля", "Вель коротко отметил у торговца: возле складов видели следы телеги в месте, где ночью обычно не ездят. «Следы — ещё не беда, — добавил он. — Но проверить стоит»."),
            ("request", "Просьба Веля", "Вель просит при случае взглянуть на запертый проход у складов. Сам от поста отойти не может. Ничего не случилось — по крайней мере, пока нет оснований так думать."),
            ("rumor", "Наблюдение Веля", "Вель заметил, что возле складов несколько вечеров задерживался незнакомый возчик. Кто это — он не знает."),
        ],
        "lior": [
            ("meeting", "Лиор предлагает пересечься", f"Лиор собирается задержаться и предлагает встретиться со Сказом завтра в месте «{meeting_location}». Если Сказ согласится, возчик подождёт до двух дней."),
            ("message", "Весть с Серого тракта", "Лиор передал с возчиком: «Скоро снова ухожу на Серый тракт. Если пересечёмся до отъезда, могу прихватить твой свёрток. Только скажи заранее — телега не бездонная»."),
            ("offer", "Предложение Лиора", "Лиор предлагает место в телеге до следующего привала. Взамен нужна помощь с тяжёлым тюком. «Не благотворительность, сам понимаешь, — приписал он. — Но и грабить тебя не собираюсь»."),
            ("rumor", "Дорожный слух Лиора", "Лиор слышал от другого возчика, что часть тракта размыло дождями. Сам он дорогу не проверял."),
        ],
        "ennek": [
            ("meeting", "Эннек ищет Сказа", f"Эннек передал, что хотел бы увидеться со Сказом завтра в месте «{meeting_location}». Он подождёт там до двух дней, если тот примет приглашение."),
            ("message", "Записка Эннека", "Эннек оставил весть с пристани: течение принесло деревянную вещицу, которой он прежде не видел. «Река редко возвращает одно и то же, — приписал лодочник. — Приходи погляди, пока её снова не унесло»."),
            ("request", "Просьба лодочника", "Эннек просит помочь перенести пару ящиков к лодке до следующего рейса. Плату он не обещает, но готов обсудить обмен."),
            ("rumor", "Речная байка Эннека", "Эннек пересказал рыбацкую байку: у тихой воды будто бы всплывают вещи, потерянные много лет назад. Сам он ничего не видел, но заметил: рыбаки рассказывали это без обычного смеха."),
        ],
    }
    choices = options.get(npc_id, [])
    if not allow_meeting:
        choices = [item for item in choices if item[0] != 'meeting']
    if trust <= -3:
        return [item for item in choices if item[0] == "rumor"]
    if trust < 2:
        return [item for item in choices if item[0] in ("message", "rumor")]
    if trust < 5:
        return [item for item in choices if item[0] != "offer"]
    return choices



def _promise_followup_options(npc_id, day_index):
    """Offer one timely, non-accusatory check-in about an accepted promise.

    The reminder becomes eligible on the fifth world day after the request,
    and remains eligible until the first available initiative slot. A durable
    event-title check prevents repeats even after the reminder is resolved.
    It never claims the promise was kept or broken.
    """
    options = []
    for promise in get_skaz_npc_promises("open", 50):
        if promise.get("npc_id") != npc_id or promise.get("event_id") is None:
            continue
        source_event = get_skaz_npc_event(promise["event_id"])
        if not source_event:
            continue
        if int(day_index) < int(source_event["day_index"]) + 5:
            continue
        npc_name = promise["npc_name"]
        text = promise["promise_text"]
        title = f"Вопрос {npc_name} об обещании №{promise['id']}"
        if has_skaz_npc_event(npc_id, "message", title):
            continue
        options.append((
            "message",
            title,
            f"{npc_name} помнит, что Сказ обещал: «{text}». "
            "Он без нажима спрашивает, как продвигается дело. "
            "Это только вопрос: исход обещания пока неизвестен.",
        ))
    return options

def daily_npc_life(snapshot, created_at=None, adventure=None):
    """Advance encounters and independent NPC initiatives once per simulated day."""
    day = int(snapshot["day_index"])
    created = created_at or f"world-day-{day}"
    encounter = None
    # Clear unattended invitations/messages before checking who may initiate.
    expire_skaz_npc_events(day, max_age=7)
    relationships = get_skaz_npc_relationships()
    routines = _daily_routines(day, relationships)
    available = available_npcs(snapshot, routines)
    quiet_day = (adventure or {}).get("kind") in ("quiet", "rest")
    encounter_chance = 16 if quiet_day else 54
    initiative_chance = 10 if quiet_day else 28
    if available and _pick(day, "encounter-chance", 100) < encounter_chance:
        npc_id = available[_pick(day, "npc", len(available))]
        npc = NPCS[npc_id]
        trust_by_npc = {
            item["npc_id"]: int(item.get("trust", 0)) for item in relationships
        }
        scene = _scene_for_npc(
            npc_id, day,
            location=snapshot.get("location"),
            weather=snapshot.get("weather"),
            trust=trust_by_npc.get(npc_id, 0),
        )
        record_skaz_npc_encounter(day, npc_id, npc["name"], snapshot["location"], scene, created)
        history = get_skaz_npc_history(npc_id, 1)
        encounter = history[-1] if history and history[-1]["day_index"] == day else None

    # Initiatives depend on actual acquaintance, trust and remembered history.
    # Canon characters are excluded: their actions require book evidence.
    relationships = get_skaz_npc_relationships()
    pending_by_npc = {event["npc_id"] for event in get_skaz_npc_events("pending", 30)}
    eligible = [
        item for item in relationships
        if item["last_day"] < day
        and item["npc_id"] in NPCS
        and item["npc_id"] in NPC_ROUTINES
        and not NPCS[item["npc_id"]].get("canonical")
        and int(item.get("trust", 0)) > -5
        and item["npc_id"] not in pending_by_npc
        and (
            get_skaz_npc_last_event_day(item["npc_id"]) is None
            or day - get_skaz_npc_last_event_day(item["npc_id"]) >= 5
        )
    ]
    if eligible and _pick(day, "initiative-chance", 100) < initiative_chance:
        selected = eligible[_pick(day, "initiative-npc", len(eligible))]
        npc_id = selected["npc_id"]
        next_routine = _routine_for_npc(npc_id, day + 1)
        meeting_areas = ROUTINE_MEETING_AREAS.get(next_routine["place"], set()) if next_routine else set()
        # An invitation must match the resident's actual next-day routine.
        # Otherwise a generated "wait for me there" would silently teleport them.
        meeting_is_geographically_plausible = snapshot["location"] in meeting_areas
        trust = int(selected.get("trust", 0))
        options = _initiative_options(
            npc_id,
            trust,
            snapshot["location"],
            allow_meeting=meeting_is_geographically_plausible,
        )
        # A resident may gently follow up on an old promise, but only once at
        # its fixed fifth-day mark and only while the promise is still open.
        if trust > -3:
            options = _promise_followup_options(npc_id, day) + options
        if options:
            event_type, title, body = options[_pick(day, "initiative-kind", len(options))]
            create_skaz_npc_event(npc_id, NPCS[npc_id]["name"], day,
                                  event_type, title, body, created,
                                  location=snapshot["location"])

    meeting_outcomes = advance_skaz_npc_meetings(day, snapshot["location"], created)
    relationships = get_skaz_npc_relationships()
    return {
        "encounter": encounter,
        "meeting_outcomes": meeting_outcomes,
        "meetings": get_skaz_npc_meetings("waiting", 10),
        "relationships": relationships,
        "daily_routines": routines,
        "initiatives": get_skaz_npc_events("pending", 5),
        "promises": get_skaz_npc_promises("open", 10),
        "debts": get_skaz_npc_debts("open", limit=20),
    }


def npc_life_snapshot(snapshot):
    """Read the current state of Skaz's acquaintances without creating new events."""
    day = int(snapshot["day_index"])
    return {
        "encounter": get_skaz_npc_encounter(day),
        "meeting_outcomes": [],
        "meetings": get_skaz_npc_meetings("waiting", 10),
        "relationships": get_skaz_npc_relationships(),
        "daily_routines": _daily_routines(day, get_skaz_npc_relationships()),
        "initiatives": get_skaz_npc_events("pending", 5),
        "promises": get_skaz_npc_promises("open", 10),
        "debts": get_skaz_npc_debts("open", limit=20),
    }


def accept_npc_meeting(event_id, created_at):
    """Only bot-created residents can accept an invitation; canon people are protected."""
    event = get_skaz_npc_event(event_id)
    if not event or event["event_type"] != "meeting" or event["status"] != "pending":
        return None
    npc = NPCS.get(event["npc_id"])
    if not npc or npc.get("canonical"):
        return None
    return create_skaz_npc_meeting(event_id, created_at)


def decline_npc_meeting(event_id):
    event = get_skaz_npc_event(event_id)
    if not event or event["event_type"] != "meeting" or event["status"] != "pending":
        return False
    npc = NPCS.get(event["npc_id"])
    if not npc or npc.get("canonical"):
        return False
    return decline_skaz_npc_meeting(event_id)


def format_npc_meetings():
    meetings = get_skaz_npc_meetings("waiting", 20)
    if not meetings:
        return "Пока никто не ждёт Сказа на назначенной встрече."
    lines = ["ВСТРЕЧИ, НА КОТОРЫЕ СКАЗ СОГЛАСИЛСЯ:"]
    for meeting in meetings:
        lines.append(
            f"• {meeting['npc_name']} ждёт в «{meeting['location']}» "
            f"начиная с дня {meeting['scheduled_day']}; ожидание — до двух дней после назначенного."
        )
    return "\n".join(lines)



def format_npc_day_report(life):
    """Summarize today's known acquaintance activity for the /life report."""
    lines = []
    encounter = life.get("encounter")
    if encounter:
        lines.append(
            f"Сегодня я пересёкся с {encounter['npc_name']} в «{encounter['location']}»: {encounter['scene']}."
        )
    routines = life.get("daily_routines", [])
    if routines:
        lines.append("По привычному распорядку знакомые сегодня заняты своим:")
        for routine in routines[:6]:
            lines.append(f"• {routine['npc_name']}: {routine['activity']} — обычно в месте «{routine['place']}».")
        lines.append("Это их обычные дела, а не утверждение, что я лично видел каждого сегодня.")
    elif not encounter:
        lines.append("Сегодня я никого из знакомых не встретил. У каждого, должно быть, свои заботы.")
    return chr(10).join(lines)


def format_npc_context(life):
    lines = [
        "ЗНАКОМСТВА И ОТНОШЕНИЯ СКАЗА (ботная повседневность; не переписывает книжные события):"
    ]
    for item in life.get("relationships", [])[:8]:
        trust = int(item.get("trust", 0))
        trust_label = "настороженность" if trust <= -3 else ("доверие" if trust >= 3 else "ровные отношения")
        lines.append(
            f"- {item['npc_name']}: знакомы {item['encounters']} раз(а); "
            f"отношение: {item['bond']}; {trust_label} ({trust:+d}); последняя встреча: "
            f"{item.get('last_location') or 'место неизвестно'}."
        )
        if trust <= -5:
            lines.append("  Поведение: держит дистанцию, не обязан помогать или поддерживать разговор; примирение требует поступков.")
        elif trust <= -2:
            lines.append("  Поведение: помнит неприятное и может отвечать сдержанно; не изображай прежнюю близость.")
        elif trust >= 5:
            lines.append("  Поведение: доверяет заметно больше, охотнее делится мелочами и может предложить помощь, но не обязан соглашаться на всё.")
        elif trust >= 2:
            lines.append("  Поведение: становится теплее и охотнее поддерживает разговор.")

        # Concrete deeds are the relationship's lived history, not decorative
        # statistics. Keep their direction and wording intact; never invent a
        # matching scene or claim the other person witnessed something unseen.
        deeds = get_skaz_npc_deeds(item["npc_id"], 3)
        if deeds:
            lines.append("  Поступки, которые уже записаны в нашей истории:")
            for deed in deeds:
                lines.append(
                    f"  • {deed['description']} (изменение доверия {int(deed['trust_delta']):+d})."
                )

        npc_promises = [
            promise for promise in life.get("promises", [])
            if promise.get("npc_id") == item["npc_id"]
        ]
        for promise in npc_promises:
            lines.append(
                f"  • Незакрытое обещание Сказа: «{promise['promise_text']}». "
                "Не считать выполненным, пока Сказ явно не подтвердит результат."
            )

        npc_debts = [
            debt for debt in life.get("debts", [])
            if debt.get("npc_id") == item["npc_id"]
        ]
        for debt in npc_debts:
            owner = "Сказ должен этому человеку" if debt["debtor"] == "skaz" else "этот человек должен Сказу"
            lines.append(
                f"  • Незакрытый долг: {owner} — «{debt['description']}». "
                "Не выдумывать возврат или новую договорённость."
            )
    if not life.get("relationships"):
        lines.append("У Сказа пока нет устойчивых знакомств.")


    routines = life.get("daily_routines", [])
    if routines:
        lines.append("СЕГОДНЯШНИЕ ЗАНЯТИЯ ЗНАКОМЫХ (внутренняя справка; Сказ не видел всё это лично):")
        for routine in routines[:8]:
            lines.append(f"- {routine['npc_name']}: {routine['activity']}; обычное место на сегодня — {routine['place']}.")
        lines.append("Не приписывай Сказу знание деталей, которых он не мог узнать. Если он далеко, это не означает, что он следит за знакомым.")

    encounter = life.get("encounter")
    if encounter:
        npc = NPCS.get(encounter["npc_id"], {})
        lines.append(
            f"СЕГОДНЯШНЯЯ ВСТРЕЧА: Сказ встретил {encounter['npc_name']} "
            f"в месте «{encounter['location']}»: {encounter['scene']}."
        )
        if npc.get("canonical"):
            lines.append(
                "Это канонический персонаж. Не придумывай ей биографию, "
                "характер, дальнейшую судьбу или сведения о Гарту сверх lore. "
                "Описывай только эту небольшую встречу Telegram-линии."
            )
        else:
            lines.append(
                "Это уже записанное событие его личной жизни. Не меняй участника, "
                "место или исход встречи; можешь естественно рассказать о ней."
            )
    else:
        lines.append(
            "Сегодняшняя встреча не состоялась или не попала в хронику. "
            "Не выдумывай встречу только ради ответа."
        )

    # Open promises and debts are rendered inside each NPC relationship above.
    # Do not repeat them in a second global list: duplication wastes prompt space
    # and can make one obligation look like two separate commitments.

    for meeting in life.get("meetings", []):
        lines.append(
            f"ПРИНЯТАЯ ВСТРЕЧА: {meeting['npc_name']} ждёт Сказа в «{meeting['location']}» начиная с дня {meeting['scheduled_day']}. Если Сказ не появится до конца второго дня ожидания, встреча сорвётся. Не утверждай, что они уже встретились."
        )
    for outcome in life.get("meeting_outcomes", []):
        if outcome["status"] == "met":
            lines.append(f"ВСТРЕЧА СОСТОЯЛАСЬ: Сказ встретился с {outcome['npc_name']} в «{outcome['location']}». Это записанный факт.")
        else:
            lines.append(f"ВСТРЕЧА СОРВАЛАСЬ: {outcome['npc_name']} ждал Сказа в «{outcome['location']}», но тот не пришёл. Отношение изменилось; не придумывай оправдание за Сказа.")

    initiatives = life.get("initiatives", [])
    if initiatives:
        lines.append("ИНИЦИАТИВА ЖИТЕЛЕЙ (события уже записаны, не выдумывай их исход):")
        for event in initiatives:
            lines.append(
                f"- №{event['id']}, день {event['day_index']}: {event['title']}. "
                f"{event['body']} Тип: {event['event_type']}."
                + (f" Принять встречу: /meet_accept {event['id']}; отказаться: /meet_decline {event['id']}."
                   if event["event_type"] == "meeting" else "")
            )
        lines.append(
            "Эти события можно упомянуть естественно. Просьба не означает, "
            "что Сказ согласился; слух не является фактом."
        )

    lines.append(
        "Знакомства развиваются постепенно: одна встреча не делает людей близкими "
        "друзьями. У NPC есть собственные дела, характер и мнение о Сказе; они не "
        "обязаны всегда соглашаться с ним или быть рядом. Ботные жители не становятся "
        "книжным каноном."
    )
    known_goals = life.get("known_goals", [])
    if known_goals:
        lines.append("ДОЛГИЕ ДЕЛА ЗНАКОМЫХ, О КОТОРЫХ СКАЗ УЖЕ УЗНАЛ:")
        seen_goals = set()
        for goal in known_goals:
            if goal["npc_id"] not in seen_goals:
                state = "завершено" if goal["status"] == "completed" else "ещё продолжается"
                lines.append(f"- {goal['npc_name']}: {goal['title']} ({state}).")
                seen_goals.add(goal["npc_id"])
            if goal.get("description"):
                lines.append(
                    f"  Источник: личная встреча в день {goal['discovered_day']}; "
                    f"мне стало известно, что {goal['description']}."
                )
    return "\n".join(lines)



def format_npc_profile(query):
    """Show one acquaintance's durable encounter history and pending matters."""
    query = (query or "").strip().casefold()
    if not query:
        return "Напиши имя знакомого: /people Рем"
    matches = [
        (npc_id, npc) for npc_id, npc in NPCS.items()
        if query in npc["name"].casefold() or query == npc_id.casefold()
    ]
    if not matches:
        return "Не знаю такого человека. Посмотри список знакомых командой /people."
    if len(matches) > 1:
        return "Уточни, кого именно имеешь в виду: " + ", ".join(npc["name"] for _, npc in matches)

    npc_id, npc = matches[0]
    relationships = {
        item["npc_id"]: item for item in get_skaz_npc_relationships()
    }
    relation = relationships.get(npc_id)
    if not relation:
        return (
            f"{npc['name']} — {npc['role']}. "
            "В личной летописи Сказа пока нет записанных встреч с ним."
        )

    history = get_skaz_npc_history(npc_id, 12)
    deeds = get_skaz_npc_deeds(npc_id, 8)
    promises = [p for p in get_skaz_npc_promises("open", 30) if p["npc_id"] == npc_id]
    debts = get_skaz_npc_debts("open", npc_id=npc_id, limit=20)
    pending = [
        event for event in get_skaz_npc_events("pending", 30)
        if event["npc_id"] == npc_id
    ]
    lines = [
        f"{npc['name']} — {npc['role']}.",
        f"Отношения: {relation['bond']}. Встреч: {relation['encounters']}. Доверие: {relation.get('trust', 0):+d}.",
        f"Первая встреча: день {relation['first_day']}; последняя: день {relation['last_day']}, {relation['last_location']}.",
        "История встреч:",
    ]
    if history:
        for item in history:
            lines.append(
                f"• День {item['day_index']}, {item['location']}: {item['scene']}."
            )
    else:
        lines.append("• Записей о встречах пока нет.")
    if pending:
        lines.append("Незаконченные дела:")
        for event in pending:
            if event["event_type"] == "meeting":
                action = f"(/meet_accept {event['id']} — согласиться; /meet_decline {event['id']} — отказаться)"
            elif event["event_type"] == "request":
                action = f"(/people_done {event['id']} — отметить просьбу выполненной)"
            else:
                action = f"(/people_done {event['id']} — отметить прочитанным или закрыть)"
            lines.append(f"• №{event['id']} — {event['title']}: {event['body']} {action}")
    else:
        lines.append("Незаконченных дел пока нет.")
    if promises:
        lines.append("Открытые обещания:")
        for promise in promises:
            lines.append(f"• №{promise['id']}: {promise['promise_text']} (/promise_done {promise['id']} или /promise_break {promise['id']})")
    if debts:
        lines.append("Невозвращённые долги:")
        for debt in debts:
            owner = "Сказ должен" if debt["debtor"] == "skaz" else "ему должны"
            lines.append(f"• №{debt['id']}: {owner} {debt['npc_name']} — {debt['description']} (/debt_paid {debt['id']})")
    trust = int(relation.get("trust", 0))
    if trust <= -5:
        lines.append("Настроение отношений: сильная обида или недоверие. Одного разговора может быть недостаточно для примирения.")
    elif trust <= -2:
        lines.append("Настроение отношений: осторожность; человек может помнить неприятный поступок.")
    elif trust >= 5:
        lines.append("Настроение отношений: устойчивое доверие.")
    elif trust >= 2:
        lines.append("Настроение отношений: доброжелательность растёт.")
    if deeds:
        lines.append("Последние поступки:")
        for deed in deeds:
            lines.append(f"• {deed['description']} (доверие {deed['trust_delta']:+d})")
    if npc.get("canonical"):
        lines.append(
            "Важно: это канонический персонаж. Ботовая летопись не устанавливает "
            "её дальнейшую судьбу и не дополняет книжную биографию."
        )
    return "\n".join(lines)

def format_acquaintances():
    relationships = get_skaz_npc_relationships()
    if not relationships:
        return "Пока ни с кем не успел толком познакомиться. Город большой."
    lines = ["С кем Сказ уже знаком:"]
    for item in relationships:
        lines.append(
            f"• {item['npc_name']} — {item['bond']}; встречались "
            f"{item['encounters']} раз(а). Последний раз: "
            f"{item.get('last_location') or 'место не записано'}."
        )
    return "\n".join(lines)
