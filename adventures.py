"""Persistent, varied personal life events for Telegram Skaz; not book canon."""
import hashlib
from datetime import datetime, timezone

from storage import get_skaz_adventure, save_skaz_adventure

# A mixture of active days and days when nothing worth telling happened.
SCENES = (
    {"kind":"quiet","place":"текущее место","summary":"День прошёл без особых происшествий. Сказ занимался своими делами и не считает, что каждую минуту нужно превращать в историю.","cast":"никого особенного"},
    {"kind":"errand","place":"Соляной ряд","summary":"Сказ отправился по мелкому делу, но задержался из-за спора двух торговцев и вернулся позже, чем рассчитывал.","cast":"Тирса"},
    {"kind":"meeting","place":"лавка Рема","summary":"Рем попросил помочь перенести стопку переплётных досок; одна из них оказалась липкой, и оба долго выясняли почему.","cast":"Рем"},
    {"kind":"rumour","place":"у складов","summary":"Сказ услышал разговор о странном свете между складами. При дневном свете следов не нашлось.","cast":"Вель"},
    {"kind":"shop","place":"лавка Китана","summary":"Сказ заглянул в лавку Китана. За прилавком оказался не тот, кого он ожидал, и разговор затянулся.","cast":"Китан или Заплатка"},
    {"kind":"walk","place":"улица Скорняков","summary":"Сказ увязался за тележкой, которая скрипела в такт его шагам, и потерял время, выясняя почему.","cast":"случайный торговец"},
    {"kind":"tavern","place":"«Пинта»","summary":"Сказ зашёл погреться и услышал спор о том, можно ли продать сон, если проснулся раньше его конца.","cast":"посетители «Пинты»"},
    {"kind":"journey","place":"Серый тракт","summary":"Сказ выбрался за город и часть пути прошёл с попутчиками. Дорога оказалась длиннее, чем обещали на карте.","cast":"дорожные торговцы"},
    {"kind":"discovery","place":"Лес колокольцев","summary":"На опушке Сказ нашёл следы недавнего костра и обрывок дорожной ленты. Кто оставил их, он не выяснил.","cast":"никого"},
    {"kind":"visit","place":"Долгий Брод","summary":"Сказ задержался в Долгом Броде: тамошние разговоры оказались интереснее, чем он ожидал.","cast":"Мара"},
    {"kind":"river","place":"Тихая Заводь","summary":"На пристани Сказ разговорился с лодочником, который рассказывал о вещах, принесённых рекой.","cast":"Эннек"},
    {"kind":"delay","place":"дорога","summary":"Планы Сказа сорвались из-за погоды и чужой телеги поперёк дороги. Он решил не торопиться.","cast":"случайный возчик"},
    {"kind":"home","place":"комната Сказа","summary":"Сказ провёл день дома: перебирал найденные мелочи, чинил то, что сам же сломал, и никого не хотел видеть.","cast":"никого"},
    {"kind":"market","place":"Малая Скобяная","summary":"Сказ обнаружил у торговца странную безделушку и долго торговался, хотя сам ещё не решил, нужна ли она ему.","cast":"торговец"},
    {"kind":"news","place":"постоялый двор","summary":"Сказ услышал от путника новость из дальних мест. История показалась любопытной, но проверить её пока нечем.","cast":"путник"},
    {"kind":"weather","place":"за городом","summary":"Погода заставила Сказа переждать непогоду под чужим навесом. Хозяин навеса оказался разговорчивее, чем хотелось.","cast":"местный житель"},
)

def _pick(day_index, label, size):
    raw = hashlib.sha256(f"skaz-life-v2:{day_index}:{label}".encode("utf-8")).digest()
    return int.from_bytes(raw[:8], "big") % size

def daily_adventure(day_index, now=None, snapshot=None):
    """Create one immutable day record; quiet days are intentional."""
    # Backward compatibility: older callers/tests passed a datetime as argument 2.
    if now is not None and not isinstance(now, datetime) and snapshot is None:
        snapshot, now = now, None
    existing = get_skaz_adventure(day_index)
    if existing:
        return existing
    chosen = SCENES[_pick(day_index, "scene", len(SCENES))]
    event = dict(chosen)
    if event["place"] == "текущее место" and snapshot:
        event["place"] = snapshot.get("location", event["place"])
    event["day_index"] = int(day_index)
    event["day_note"] = "Личная линия Telegram-Сказа; не книжный канон."
    event["created_at"] = (now or datetime.now(timezone.utc)).isoformat()
    event["world_region"] = (snapshot or {}).get("region", "не установлено")
    return save_skaz_adventure(day_index, event, event["created_at"])

def format_adventure_context(event):
    return (
        "ЛИЧНАЯ ЛЕТОПИСЬ СКАЗА (сохранённая запись, отдельная ботовая линия):\n"
        f"Место: {event['place']}. Регион: {event.get('world_region', 'не указан')}.\n"
        f"Что произошло: {event['summary']}\nКто был рядом: {event['cast']}.\n"
        "Это уже записанный факт личной жизни Сказа. Не меняй его задним числом. "
        "Тихий день тоже нормален: не выдумывай обязательные приключения, если запись спокойная."
    )
