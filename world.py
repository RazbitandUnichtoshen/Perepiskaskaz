"""Persistent, explicitly non-canonical day-to-day simulation for Telegram Skaz."""
import hashlib
import random
from datetime import datetime, timezone

from storage import get_skaz_world_state, save_skaz_world_state

# The season names are present in the book reference notes. Their exact lengths,
# ordering mechanics and year numbering below belong only to the bot simulation.
SEASONS = ("Распев", "Недожарье", "Осыпь", "Молчанка", "Пустые дни")
DAYS_PER_SEASON = 30
DAYS_PER_YEAR = DAYS_PER_SEASON * len(SEASONS)

WEATHER = (
    "мелкий колючий дождь",
    "низкие серые тучи и сырой ветер",
    "короткие просветы солнца между облаками",
    "густой утренний туман, к полудню редеющий",
    "порывистый ветер и морось",
    "серый снег, который тает на тёмном камне",
    "необычно тихое, почти неподвижное небо",
    "дождь, который к вечеру становится сильнее",
)

EVENTS = (
    "У Соляного ряда торговцы с утра спорят из-за пропавшего мешка соли.",
    "На улице Скорняков кто-то оставил у порога пустой сундук; никто не признаётся, чей он.",
    "В Квартале Охотников рано развесили новые шкуры, и весь переулок пахнет дымом.",
    "У «Пинты» ищут потерявшегося серого кота. Сказ считает, что тот просто умнее хозяина.",
    "На Малой Скобяной лавочник выставил старые вещи со странными ценниками.",
    "В Нижнем крае дети рисуют мелом на стенах и спорят, кто нарисовал самый смешной знак.",
    "У колодца на рынке разошёлся слух о телеге, которая якобы приехала без возницы.",
    "Сегодня в городе непривычно мало криков торговцев; Сказу это кажется подозрительным.",
)

RESIDENTS = (
    "Рем — переплётчик с лавкой у Нижнего края; ворчит, когда Сказ трогает бумагу мокрыми лапами.",
    "Тирса — торговка горячим настоем неподалёку от Соляного ряда; знает городские слухи, но часто приукрашивает их.",
    "Вель — ночной сторож возле складов; разговаривает мало, зато замечает, кто возвращается слишком поздно.",
)

PLACES = (
    "комната под крышей в Нижнем крае",
    "Соляной ряд",
    "улица Скорняков",
    "Квартал Охотников",
    "таверна «Пинта»",
    "Малая Скобяная",
)


def _aware(value):
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _stable_index(seed, day_index, label, size):
    digest = hashlib.sha256(f"{seed}:{day_index}:{label}".encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "big") % size


def _ensure_anchor(now):
    state = get_skaz_world_state()
    if state and state.get("anchor_utc"):
        return state
    state = {
        "anchor_utc": _aware(now).isoformat(),
        "seed": "skaz-kagalot-world-v1",
        "calendar_note": "Календарная механика ботовая, не книжный канон.",
    }
    save_skaz_world_state(state, _aware(now).isoformat())
    return state


def world_snapshot(now=None):
    """Return a reproducible Kagalot day; one simulated day passes per real 24 hours."""
    now = _aware(now or datetime.now(timezone.utc))
    state = _ensure_anchor(now)
    try:
        anchor = _aware(datetime.fromisoformat(state["anchor_utc"]))
    except (KeyError, TypeError, ValueError):
        state = {
            "anchor_utc": now.isoformat(),
            "seed": "skaz-kagalot-world-v1",
            "calendar_note": "Календарная механика ботовая, не книжный канон.",
        }
        save_skaz_world_state(state, now.isoformat())
        anchor = now
    elapsed = max(0, int((now - anchor).total_seconds()))
    day_index, seconds_in_day = divmod(elapsed, 86400)
    year = day_index // DAYS_PER_YEAR + 1
    day_of_year = day_index % DAYS_PER_YEAR
    season_index = day_of_year // DAYS_PER_SEASON
    day_of_season = day_of_year % DAYS_PER_SEASON + 1
    hour = seconds_in_day // 3600
    minute = (seconds_in_day % 3600) // 60

    if hour < 6 or hour >= 23:
        location = PLACES[0]
    elif hour < 10:
        location = PLACES[1]
    elif hour < 14:
        location = PLACES[2]
    elif hour < 18:
        location = PLACES[3]
    elif hour < 22:
        location = PLACES[4]
    else:
        location = PLACES[5]

    seed = state.get("seed", "skaz-kagalot-world-v1")
    season = SEASONS[season_index]
    weather = WEATHER[_stable_index(seed, day_index, "weather", len(WEATHER))]
    event = EVENTS[_stable_index(seed, day_index, "event", len(EVENTS))]
    resident = RESIDENTS[_stable_index(seed, day_index, "resident", len(RESIDENTS))]
    return {
        "day_index": day_index,
        "year": year,
        "season": season,
        "day_of_season": day_of_season,
        "time": f"{hour:02d}:{minute:02d}",
        "location": location,
        "weather": weather,
        "event": event,
        "resident": resident,
        "calendar_note": state.get("calendar_note", "Календарная механика ботовая, не книжный канон."),
    }


def format_world_context(snapshot=None):
    s = snapshot or world_snapshot()
    return (
        "ТЕКУЩЕЕ СОСТОЯНИЕ МИРА СКАЗА (постоянная симуляция, не книжный канон):\n"
        f"Место Сказа сейчас: {s['location']}.\n"
        f"Местная дата: год {s['year']}, {s['season']}, день {s['day_of_season']}. "
        f"Время: {s['time']}.\n"
        f"Погода в Кагалоте: {s['weather']}. Это вымышленная погода мира Сказа, не прогноз для реального города.\n"
        f"Сегодняшнее событие: {s['event']}\n"
        f"Из знакомых Сказа сегодня может встретиться: {s['resident']}\n"
        "Названия сезонов взяты из справочных заметок к книгам, но год, порядок, длина сезонов, "
        "точная дата, часы, погода, расписание и все перечисленные ежедневные события/местные жители "
        "относятся только к отдельной линии Telegram-Сказа. Не выдавай их за канон книг."
    )
