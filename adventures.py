"""Persistent personal adventures for Telegram Skaz; never book canon."""
import hashlib
from datetime import datetime, timezone

from storage import get_skaz_adventure, save_skaz_adventure

# All incidents and shop visits here are bot-only daily life, not events from the books.
DAILY_ADVENTURES = (
    {"kind": "errand", "place": "Соляной ряд", "summary": "Сказ пошёл за солью, но вернулся с чужой пуговицей и историей о споре двух торговцев.", "cast": "Тирса"},
    {"kind": "meeting", "place": "лавка Рема", "summary": "Рем попросил Сказа подержать тяжёлую стопку переплётных досок; одна доска оказалась подозрительно липкой.", "cast": "Рем"},
    {"kind": "rumour", "place": "у складов", "summary": "Вель рассказал о странном свете между складами. При дневном свете следов не нашлось.", "cast": "Вель"},
    {"kind": "shop", "place": "лавка Китана", "summary": "Сказ заглянул в лавку Китана посмотреть, не появилось ли чего интересного на полках.", "cast": "Китан или Заплатка"},
    {"kind": "walk", "place": "улица Скорняков", "summary": "Сказ увязался за тележкой, которая скрипела в такт его шагам, и потерял полчаса, выясняя почему.", "cast": "случайный торговец"},
    {"kind": "tavern", "place": "«Пинта»", "summary": "Сказ зашёл погреться и услышал спор о том, можно ли продать сон, если проснулся раньше его конца.", "cast": "посетители «Пинты»"},
    {"kind": "shop", "place": "лавка Китана", "summary": "Сказ увидел в лавке новую партию ламп и задержался у прилавка дольше, чем собирался.", "cast": "Заплатка"},
    {"kind": "discovery", "place": "Малая Скобяная", "summary": "Сказ нашёл на мостовой медную застёжку без пары и пока не решил, оставить ли её себе.", "cast": "никого"},
)

def _pick(day_index, label, size):
    raw = hashlib.sha256(f"skaz-adventure-v1:{day_index}:{label}".encode()).digest()
    return int.from_bytes(raw[:8], "big") % size


def daily_adventure(day_index, now=None):
    """Create one reproducible event per simulated day and persist it immutably."""
    existing = get_skaz_adventure(day_index)
    if existing:
        return existing
    event = dict(DAILY_ADVENTURES[_pick(day_index, "event", len(DAILY_ADVENTURES))])
    event["day_index"] = int(day_index)
    event["day_note"] = "Личная линия Telegram-Сказа; не книжный канон."
    event["created_at"] = (now or datetime.now(timezone.utc)).isoformat()
    return save_skaz_adventure(day_index, event, event["created_at"])


def format_adventure_context(event):
    return (
        "ЛИЧНОЕ ПРИКЛЮЧЕНИЕ СКАЗА ЗА ЭТОТ ДЕНЬ (сохранённое событие, не книжный канон):\n"
        f"Место: {event['place']}.\n"
        f"Что произошло: {event['summary']}\n"
        f"Кто был рядом: {event['cast']}.\n"
        "Считай это уже произошедшим фактом личной жизни Сказа. Не меняй его задним числом; "
        "можно естественно добавлять детали в разговоре, но не противоречить записи."
    )
