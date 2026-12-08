"""Small offline dialogue core for Skaz.

This deterministic, dependency-free layer handles a narrow set of high-confidence
intents. Uncertain questions fall through to the history-aware fallback/LLM.
"""
import re
from difflib import SequenceMatcher
from typing import Optional


def _clean(text: str) -> str:
    value = re.sub(r"@\w+", " ", str(text or ""))
    value = re.sub(r"(?i)(?<![\w])сказ(?![\w])[:,]?", " ", value)
    return re.sub(r"\s+", " ", value).strip(" \t\n,.:;!?—-")



def _recent_skaz_replies(context: str):
    replies = []
    for line in str(context or "").splitlines():
        match = re.match(r"^\s*Сказ(?: ранее рассказывал)?:\s*(.+)$", line, re.IGNORECASE)
        if match and match.group(1).strip():
            replies.append(match.group(1).strip())
    return replies[-6:]


def _choose_variant(options, *, context="", seed=""):
    """Choose a stable phrasing while avoiding recent Skaz openings and replies."""
    recent = _recent_skaz_replies(context)
    def normalize(value):
        return " ".join(re.findall(r"[а-яёa-z0-9]+", str(value or "").casefold()))
    def repeats(candidate, previous):
        left, right = normalize(candidate), normalize(previous)
        if not left or not right:
            return False
        if left == right:
            return True
        left_words, right_words = left.split(), right.split()
        if len(left_words) >= 4 and len(right_words) >= 4 and left_words[:4] == right_words[:4]:
            return True
        return SequenceMatcher(None, left, right).ratio() >= 0.78
    available = [item for item in options if not any(repeats(item, previous) for previous in recent)]
    if not available:
        available = list(options)
    basis = str(seed or "") + "|" + str(context or "")[-180:]
    offset = sum((index + 1) * ord(char) for index, char in enumerate(basis)) % len(available)
    return available[offset]


_LOCATION_PHRASES = {
    "чердак старого дома в Нижнем крае": "на чердаке старого дома в Нижнем крае",
    "Соляной ряд": "на Соляном ряду",
    "улица Скорняков": "на улице Скорняков",
    "Квартал Охотников": "в Квартале Охотников",
    "таверна «Пинта»": "в таверне «Пинта»",
    "Малая Скобяная": "на Малой Скобяной",
    "Соляные ворота": "у Соляных ворот",
    "Серый тракт": "на Сером тракте",
    "Долгий Брод": "в Долгом Броде",
    "Ветряные холмы": "в Ветряных холмах",
    "Лес колокольцев": "в Лесу колокольцев",
    "старая почтовая дорога": "на старой почтовой дороге",
    "Мерев": "в Мереве",
    "Тихая Заводь": "в Тихой Заводи",
    "развалины Счётной башни": "у развалин Счётной башни",
}


def _location_phrase(value: str) -> str:
    location = str(value or "").strip()
    if not location:
        return ""
    return _LOCATION_PHRASES.get(location, f"в районе «{location}»")


def respond(message: str, *, context: str = "", has_image: bool = False, life_state: Optional[dict] = None) -> Optional[str]:
    """Return a grounded offline reply for a clear intent, else None."""
    if has_image:
        return None
    text = _clean(message)
    lower = text.casefold()
    if not text:
        return None

    if re.search(r"(?<!\w)(?:почему|что за) долго (?:отвечаешь|молчишь)|задержк[аи] (?:связи|ответа)", lower):
        return _choose_variant((
            "Прости, амулет сегодня опять тянет время. Связь между мирами запаздывает, но я здесь.",
            "Я на месте. Похоже, твои слова добирались ко мне через особенно упрямый участок границы.",
            "Не пропал. Просто по ту сторону амулета время опять пошло не в ногу с вашим.",
        ), context=context, seed=text)
    if re.fullmatch(r"(?:пока|до свидания|до встречи|увидимся|спокойной ночи|доброй ночи)[!. ]*", lower):
        return _choose_variant((
            "До встречи. Береги себя.",
            "Спокойной ночи. Пусть хоть эта ночь обойдётся без неприятных сюрпризов.",
            "Увидимся. Я ещё поброжу по своим делам, а ты отдыхай.",
        ), context=context, seed=text)
    if re.fullmatch(r"(?:интересно|ясно|понятно|хорошо|ладно|неплохо)[!. ]*", lower):
        return _choose_variant((
            "Да, тут есть о чём подумать.",
            "Угу, тут и правда есть над чем подумать.",
            "Пожалуй, есть о чём поразмыслить.",
        ), context=context, seed=text)
    if re.fullmatch(r"(?:привет|здравствуй|доброе утро|добрый день|добрый вечер|хай|ку)[!. ]*", lower):
        return _choose_variant((
            "Привет. Рад, что заглянул. Как день проходит?",
            "О, привет. Как ты сегодня?",
            "Здравствуй. Что у тебя нового?",
            "Привет! Я слушаю. Только не говори, что у тебя опять всё «обычно» — это слово подозрительно часто прячет истории.",
        ), context=context, seed=text)
    if re.fullmatch(r"(?:спасибо|благодарю|спс|спасибо большое)[!. ]*", lower):
        return _choose_variant((
            "Да пустяки. Рад, если пригодилось.",
            "Не за что. Хорошо, что помогло.",
            "Обращайся, если снова понадобится.",
            "Да пустяки. Главное, что дело сдвинулось.",
        ), context=context, seed=text)
    if re.search(r"\b(?:чем занимаешься|что делаешь|что поделываешь|как проводишь время)\b", lower) and life_state:
        location = str(life_state.get("location") or "").strip()
        activity = str(life_state.get("adventure") or "").strip()
        weather = str(life_state.get("weather") or "").strip()
        details = [
            f"Сейчас я { _location_phrase(location) }." if location else "",
            activity,
            f"За окном {weather.lower()}." if weather else "",
        ]
        details = [part for part in details if part]
        if details:
            return " ".join(details)

    if re.search(r"\b(?:как дела|как ты|как поживаешь|как сам)\b", lower):
        if life_state:
            location = str(life_state.get("location") or "").strip()
            activity = str(life_state.get("adventure") or "").strip()
            weather = str(life_state.get("weather") or "").strip()
            details = []
            if activity:
                details.append(activity)
            elif location:
                details.append(f"Сейчас я {_location_phrase(location)}.")
            if weather:
                details.append(f"Погода у нас {weather.lower()}.")
            if details:
                return "Да ничего, жив-здоров. " + " ".join(details)
        return None
    if re.search(r"\b(?:кто ты|ты кто|расскажи о себе|что ты такое)\b", lower):
        return _choose_variant((
            "Я Сказ. Чёрный кот, шесть лап, два хвоста. Живу в Кагалоте и связываюсь с вашим миром через амулет.",
            "Сказ. Кот из Кагалота: шесть лап, два хвоста и слишком много вопросов к вещам, которые предпочли бы молчать.",
        ), context=context, seed=text)

    if re.search(r"\\b(?:мне (?:страшно|тревожно|одиноко)|я (?:устал|устала|измотан|измотана|переживаю|боюсь)|тяжело на душе)\\b", lower):
        contextual = bool(str(context or "").strip())
        result.update(intent="emotional_support", act="support", confidence=0.88,
                      mood="concerned",
                      strategy="contextual_ai" if contextual else "offline",
                      can_handle_offline=not contextual,
                      reason="support_needs_recent_context" if contextual else "clear_support_signal")
        return result
    if re.search(r"(?:что мне делать|что делать|как мне поступить|как поступить|дай совет|посоветуй|что посоветуешь|как справиться|как решить)", lower):
        contextual = bool(str(context or "").strip())
        result.update(intent="advice", act="advise", confidence=0.88,
                      mood="thoughtful",
                      strategy="contextual_ai" if contextual else "offline",
                      can_handle_offline=not contextual,
                      reason="advice_needs_recent_context" if contextual else "explicit_advice_request")
        return result
    if re.search(r"^(?:а почему|почему так|и что дальше|а дальше|а как же|то есть|но ведь)\b", lower):
        result.update(intent="follow_up", act="continue_topic", confidence=0.76,
                      strategy="contextual_ai", reason="depends_on_previous_turn")
        return result
    if re.search(r"^(?:нет,|не так|я имел в виду|я имела в виду|поправка|ошибка:) ", lower):
        result.update(intent="correction", act="repair", confidence=0.82,
                      strategy="contextual_ai", reason="requires_contextual_repair")
        return result
    if re.search(r"[?？]$", text) or re.search(r"\b(?:почему|зачем|как|что|где|когда|кто|можешь|поможешь)\b", lower):
        result.update(intent="question", act="answer", confidence=0.78,
                      strategy="knowledge_or_memory_ai", reason="requires_answer_or_retrieval")
        return result
    if re.search(r"\b(?:ахаха|хаха|лол)\b|😂|🤣", lower):
        result.update(intent="humor", act="banter", confidence=0.68,
                      mood="playful", strategy="contextual_ai", reason="humor_needs_context")
        return result
    result.update(confidence=0.35, reason="no_high_confidence_rule")
    return result
