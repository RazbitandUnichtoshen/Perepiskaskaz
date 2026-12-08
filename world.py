"""Living, persistent bot-only world simulation for Telegram Skaz.

Geography and events in this module are a separate roleplay layer. They are
not additions to the canon of the Slomany Skaz books.
"""
import hashlib
from datetime import datetime, timezone

from storage import get_skaz_world_state, save_skaz_world_state

SEASONS = ("Распев", "Недожарье", "Осыпь", "Молчанка", "Пустые дни")
DAYS_PER_SEASON = 30
DAYS_PER_YEAR = DAYS_PER_SEASON * len(SEASONS)

WEATHER = (
    "мелкий колючий дождь", "низкие серые тучи и сырой ветер",
    "короткие просветы солнца между облаками", "густой утренний туман",
    "порывистый ветер и морось", "серый снег, тающий на тёмном камне",
    "необычно тихое, неподвижное небо", "дождь, усиливающийся к вечеру",
    "сухой ветер с запахом пыли", "редкое ясное небо после долгой сырости",
)

# All locations below are roleplay geography, not assertions about book canon.
LOCATIONS = (
    {"name": "чердак старого дома в Нижнем крае", "region": "Кагалот", "kind": "home", "nearby": "Соляной ряд, улица Скорняков, Нижний край"},
    {"name": "Соляной ряд", "region": "Кагалот", "kind": "market", "nearby": "Нижний край, Малая Скобяная"},
    {"name": "улица Скорняков", "region": "Кагалот", "kind": "street", "nearby": "Квартал Охотников, Соляной ряд"},
    {"name": "Квартал Охотников", "region": "Кагалот", "kind": "district", "nearby": "улица Скорняков, городские ворота"},
    {"name": "таверна «Пинта»", "region": "Кагалот", "kind": "tavern", "nearby": "Малая Скобяная, Нижний край"},
    {"name": "Малая Скобяная", "region": "Кагалот", "kind": "market", "nearby": "Соляной ряд, «Пинта»"},
    {"name": "Соляные ворота", "region": "окрестности Кагалота", "kind": "road", "nearby": "Кагалот, Серый тракт"},
    {"name": "Серый тракт", "region": "за Кагалотом", "kind": "road", "nearby": "Соляные ворота, Долгий Брод"},
    {"name": "Долгий Брод", "region": "за Кагалотом", "kind": "village", "nearby": "Серый тракт, Ветряные холмы"},
    {"name": "Ветряные холмы", "region": "за Кагалотом", "kind": "wilds", "nearby": "Долгий Брод, Лес колокольцев"},
    {"name": "Лес колокольцев", "region": "за Кагалотом", "kind": "forest", "nearby": "Ветряные холмы, старая почтовая дорога"},
    {"name": "старая почтовая дорога", "region": "за Кагалотом", "kind": "road", "nearby": "Лес колокольцев, Мерев"},
    {"name": "Мерев", "region": "дальние земли", "kind": "city", "nearby": "старая почтовая дорога, Тихая Заводь"},
    {"name": "Тихая Заводь", "region": "дальние земли", "kind": "port", "nearby": "Мерев, речные поселения"},
    {"name": "развалины Счётной башни", "region": "дальние земли", "kind": "ruins", "nearby": "старый тракт, Мерев"},
    # Original Telegram-side additions inspired by the western-road tales;
    # neither location is asserted to be part of the five-book canon.
    {"name": "Почтовый дом Трёх Узлов", "region": "западные дороги", "kind": "waystation", "nearby": "Борки, старая почтовая дорога, Эхо-ущелье"},
    {"name": "Сухой Поворот", "region": "западные дороги", "kind": "crossroads", "nearby": "Борки, Почтовый дом Трёх Узлов"},
)

RESIDENTS = (
    "Рем — переплётчик у Нижнего края; ворчит, когда Сказ трогает бумагу мокрыми лапами.",
    "Тирса — торговка горячим настоем у Соляного ряда; знает слухи, но приукрашивает их.",
    "Вель — ночной сторож возле складов; мало говорит и замечает поздних прохожих.",
    "Лиор — возчик с Серого тракта; меняет новости на горячую еду и не любит спешить.",
    "Мара — жена Гарта. После смерти Гарта её дальнейшее местонахождение и занятия не установлены; не приписывай ей роль хозяйки постоялого двора.",
    "Эннек — лодочник из Тихой Заводи; утверждает, что река иногда приносит вещи раньше людей.",
)

LOCAL_EVENTS = (
    "на рынке спорят из-за товара, который никто не помнит, чтобы заказывал",
    "у ворот ищут возницу, оставившего телегу и исчезнувшего без следа",
    "в трактире путешественник продаёт карту, на которой дороги меняются местами",
    "ремесленники обсуждают необычный заказ, но никто не хочет называть заказчика",
    "после ночного ветра на мостовой появились незнакомые следы",
    "у переправы задержали телегу с пустыми клетками и мокрой соломой",
    "в одном из дворов весь день играет музыка, хотя окна заколочены",
    "на постоялом дворе спорят, кто первым видел огни на дальнем холме",
    "торговец ищет пропавшую связку ключей и подозревает собственную память",
    "у старой дороги кто-то развесил новые указатели, ведущие в разные стороны",
    "в городе неожиданно подешевела соль, и торговцы явно этим недовольны",
    "на пристани разгружают ящики без опознавательных знаков",
)

WORLD_NEWS = (
    {"place": "Долгий Брод", "event": "в Долгом Броде закрыли старую переправу: вода подмыла одну из опор", "source": "возчик, ночевавший в «Пинте»", "confidence": "похоже на правду, но Сказ сам не проверял"},
    {"place": "Мерев", "event": "в Мереве несколько дней ищут мастера, который не вернулся из поездки за город", "source": "письмо, которое обсуждали на постоялом дворе", "confidence": "пока только чужие слова"},
    {"place": "Тихая Заводь", "event": "в Тихой Заводи задержали речной караван из-за странного груза без владельца", "source": "лодочник с нижнего течения", "confidence": "слух; подробности расходятся"},
    {"place": "Лес колокольцев", "event": "у Леса колокольцев путники слышали звон там, где давно нет поселений", "source": "двое дорожных торговцев", "confidence": "непроверенный рассказ"},
    {"place": "Соляные ворота", "event": "у Соляных ворот усилили досмотр телег после нескольких пропаж груза", "source": "разговор возчиков", "confidence": "вероятно, но причины неизвестны"},
    {"place": "Ветряные холмы", "event": "в Ветряных холмах пастухи временно перегнали стада ниже из-за резкой перемены погоды", "source": "путник из Долгого Брода", "confidence": "обычная дорожная новость"},
)

def _aware(value):
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)

def _index(seed, label, size):
    digest = hashlib.sha256(f"{seed}:{label}".encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "big") % size


_WORLD_ADJACENCY = {
    0:(1,2,4),1:(0,2,3,5),2:(0,1,3,4),3:(2,6),4:(0,2,5),
    5:(1,4,6),6:(3,5,7,8),7:(6,8,9),8:(6,7,9),9:(8,10),
    10:(9,11),11:(10,12,13,14,15,16),12:(11,13,14),13:(11,12),14:(11,12),
    15:(11,16),16:(11,15),
}


def next_location_id(location_id, next_day, seed=None):
    """Advance one deterministic step along an existing road connection."""
    if seed is None:
        state = get_skaz_world_state() or {}
        seed = state.get("seed", "skaz-living-world-v2")
    location_id = int(location_id)
    if _index(seed, f"travel:{int(next_day)}", 100) < 58:
        choices = _WORLD_ADJACENCY.get(location_id, ())
        if choices:
            return choices[_index(seed, f"destination:{int(next_day)}:{location_id}", len(choices))]
    return location_id


def location_id_for_day(day_index, seed=None):
    """Reconstruct the persistent route from the original home to a given day."""
    if seed is None:
        state = get_skaz_world_state() or {}
        seed = state.get("seed", "skaz-living-world-v2")
    location_id = 0
    for next_day in range(1, max(0, int(day_index)) + 1):
        location_id = next_location_id(location_id, next_day, seed)
    return location_id


def world_snapshot_for_day(day_index, location_id=None):
    """Build a stable noon snapshot for a past/current day without changing the clock."""
    state = get_skaz_world_state() or {}
    seed = state.get("seed", "skaz-living-world-v2")
    day_index = max(0, int(day_index))
    if location_id is None:
        location_id = location_id_for_day(day_index, seed)
    location = LOCATIONS[int(location_id)]
    year = day_index // DAYS_PER_YEAR + 1
    day_of_year = day_index % DAYS_PER_YEAR
    season_index = day_of_year // DAYS_PER_SEASON
    day_of_season = day_of_year % DAYS_PER_SEASON + 1
    weather = WEATHER[_index(seed, f"weather:{day_index}", len(WEATHER))]
    event = LOCAL_EVENTS[_index(seed, f"event:{day_index}", len(LOCAL_EVENTS))]
    resident = RESIDENTS[_index(seed, f"resident:{day_index}", len(RESIDENTS))]
    news = WORLD_NEWS[_index(seed, f"news:{day_index // 2}", len(WORLD_NEWS))]
    news_known = dict(news) if _index(seed, f"hears:{day_index}", 100) < 62 else None
    return {
        "day_index": day_index, "year": year,
        "season": SEASONS[season_index], "day_of_season": day_of_season,
        "time": "12:00", "location": location["name"], "region": location["region"],
        "nearby": location["nearby"], "weather": weather, "event": event,
        "resident": resident, "news": news_known,
        "route_history": [{"day": day_index, "location": location["name"]}],
        "calendar_note": state.get("calendar_note", "Календарная механика ботовая, не книжный канон."),
    }

def _ensure_anchor(now):
    state = get_skaz_world_state()
    if state and state.get("anchor_utc"):
        return state
    state = {"anchor_utc": _aware(now).isoformat(), "seed": "skaz-living-world-v2",
             "calendar_note": "Календарная механика ботовая, не книжный канон."}
    save_skaz_world_state(state, _aware(now).isoformat())
    return state

def world_snapshot(now=None):
    """Return a stable day state; location is not tied to a fixed hourly timetable."""
    now = _aware(now or datetime.now(timezone.utc))
    state = _ensure_anchor(now)
    try:
        anchor = _aware(datetime.fromisoformat(state["anchor_utc"]))
    except (KeyError, TypeError, ValueError):
        state = {"anchor_utc": now.isoformat(), "seed": "skaz-living-world-v2",
                 "calendar_note": "Календарная механика ботовая, не книжный канон."}
        save_skaz_world_state(state, now.isoformat())
        anchor = now
    elapsed = max(0, int((now - anchor).total_seconds()))
    day_index, seconds = divmod(elapsed, 86400)
    year = day_index // DAYS_PER_YEAR + 1
    day_of_year = day_index % DAYS_PER_YEAR
    season_index = day_of_year // DAYS_PER_SEASON
    day_of_season = day_of_year % DAYS_PER_SEASON + 1
    seed = state.get("seed", "skaz-living-world-v2")
    adjacency = _WORLD_ADJACENCY
    location_id=int(state.get("location_id",0))
    location_day=int(state.get("location_day",-1))
    route_history=list(state.get("route_history",[]))[-20:]
    if location_day < 0:
        location_day=0
        route_history.append({"day":0,"location":LOCATIONS[location_id]["name"]})
    while location_day < day_index:
        next_day=location_day+1
        if _index(seed,f"travel:{next_day}",100) < 58:
            choices=adjacency.get(location_id,())
            if choices:
                location_id=choices[_index(seed,f"destination:{next_day}:{location_id}",len(choices))]
        location_day=next_day
        route_history.append({"day":location_day,"location":LOCATIONS[location_id]["name"]})
        route_history=route_history[-20:]
    if state.get("location_day") != location_day or state.get("location_id") != location_id or state.get("route_history") != route_history:
        state["location_day"]=location_day
        state["location_id"]=location_id
        state["route_history"]=route_history
        save_skaz_world_state(state,now.isoformat())
    location=LOCATIONS[location_id]
    hour,minute=divmod(seconds//60,60)
    weather=WEATHER[_index(seed,f"weather:{day_index}",len(WEATHER))]
    event=LOCAL_EVENTS[_index(seed,f"event:{day_index}",len(LOCAL_EVENTS))]
    resident=RESIDENTS[_index(seed,f"resident:{day_index}",len(RESIDENTS))]
    news=WORLD_NEWS[_index(seed,f"news:{day_index // 2}",len(WORLD_NEWS))]
    hears_news=_index(seed,f"hears:{day_index}",100) < 62
    news_known=dict(news) if hears_news else None
    return {
        "day_index":day_index,"year":year,"season":SEASONS[season_index],
        "day_of_season":day_of_season,"time":f"{hour:02d}:{minute:02d}",
        "location":location["name"],"region":location["region"],
        "nearby":location["nearby"],"weather":weather,"event":event,
        "resident":resident,"news":news_known,"route_history":route_history,
        "calendar_note":state.get("calendar_note","Календарная механика ботовая, не книжный канон."),
    }

def format_world_context(snapshot=None):
    s = snapshot or world_snapshot()
    text = (
        "ЖИВОЙ МИР TELEGRAM-СКАЗА (отдельная ботовая линия, не книжный канон):\n"
        f"Местная дата: год {s['year']}, {s['season']}, день {s['day_of_season']}; время {s['time']}.\n"
        f"Сказ сейчас находится: {s['location']} — {s['region']}.\n"
        f"Поблизости: {s['nearby']}.\n"
        f"Погода здесь: {s['weather']}. Это вымышленная погода, не прогноз для реального города.\n"
        f"Местное происшествие в городе или округе: {s['event']}. Оно не обязательно происходит рядом со Сказом.\n"
        f"Один из людей, о которых он может знать: {s['resident']}\n"
        f"Недавний маршрут: {', '.join(x['location'] for x in s.get('route_history', [])[-5:])}.\n"
    )
    if s.get("news"):
        n = s["news"]
        text += (f"НОВОСТЬ, ДОШЕДШАЯ ДО СКАЗА: {n['event']}. "
                 f"Источник: {n['source']}. Надёжность: {n['confidence']}. "
                 "Это услышанная новость, не личное наблюдение; не утверждай, что Сказ знает больше сказанного.\n")
    else:
        text += "Сегодня Сказ пока не услышал достоверных новостей из дальних мест. Не заставляй его знать мировые события без источника.\n"
    text += (
        "Мир не подстраивается под вопрос пользователя: у Сказа бывают тихие дни, дела, поездки, "
        "случайные встречи и периоды, когда он занят или не знает новостей. Не описывай каждый день "
        "как обязательное приключение. География, календарная механика, погода, местные события и "
        "новости этого модуля придуманы для Telegram-линии и не являются книжным каноном. "
        "Не выдавай слух за подтверждённый факт."
    )
    return text
