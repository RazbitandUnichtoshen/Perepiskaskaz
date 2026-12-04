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
    if re.fullmatch(r"(?:привет|здравствуй|доброе утро|добрый день|добрый вечер|хай|ку)[!. ]*", lower):
        return _choose_variant((
            "Привет. Рад, что заглянул. Как день проходит?",
            "О, привет. Как ты сегодня?",
            "Здравствуй. Что у тебя нового?",
            "Привет! Я слушаю. Как поживаешь?",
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
            "Сказ. Кот из Кагалота: шесть лап, два хвоста и привычка совать нос в чужие загадки.",
        ), context=context, seed=text)

    if re.search(r"\b(?:мне (?:страшно|тревожно|одиноко)|я (?:устал|устала|измотан|измотана|переживаю|боюсь)|тяжело на душе)\b", lower):
        return ("Понимаю. Не буду делать вид, что это пустяк. Попробуй сейчас немного замедлиться: "
                "сядь в спокойном месте, сделай несколько неторопливых вдохов и выбери одного человека, которому можно написать. "
                "Если хочешь, можем спокойно разобрать, что именно давит сильнее всего.")

    asks_advice = bool(re.search(
        r"(?:что мне делать|что делать|как мне поступить|как поступить|дай совет|посоветуй|что посоветуешь|как справиться|как решить)",
        lower,
    ))
    if asks_advice:
        conflict = any(word in lower for word in ("поссор", "руг", "конфликт", "обидел", "обиделся"))
        procrastination = any(word in lower for word in ("откладываю", "прокраст", "не могу начать", "нет сил начать"))
        choice = any(word in lower for word in ("выбрать", "выбор", "между", "решиться"))
        apology = any(word in lower for word in ("извин", "виноват", "ошиб"))
        money = any(word in lower for word in ("деньг", "долг", "кредит", "зарплат", "бюджет", "траты", "расход", "сбереж"))
        fatigue = any(word in lower for word in ("устал", "усталост", "выгор", "перегруз", "не высыпа", "изнур"))
        work = any(word in lower for word in ("работ", "задач", "учёб", "учеб", "проект", "срок"))

        has_topic = conflict or procrastination or choice or apology or money or fatigue or work
        if len(text) < 24 and not has_topic:
            return "Могу посоветовать, но пока не хватает самой ситуации. Что именно произошло?"
        if conflict:
            return ("Не отвечай сгоряча. Сначала отдели, что именно тебя задело, от того, что ты предполагаешь о намерениях другого человека. "
                    "Если разговор безопасен, спокойно назови конкретный поступок и скажи, чего хочешь дальше — объяснения, извинения или договорённости.")
        if procrastination:
            return ("Не пытайся сейчас победить всё дело целиком. Выбери самый маленький следующий шаг, который займёт 10–15 минут, и сделай только его. "
                    "Потом решишь, продолжать ли; если сил действительно нет, сначала отдохни, а не ругай себя.")
        if choice:
            return ("Сравни варианты не по тому, какой выглядит идеальным, а по последствиям: что будет, если выбрать каждый, и что можно будет исправить позже. "
                    "Если один вариант обратим, а другой нет, не торопись с необратимым.")
        if apology:
            return ("Если ты действительно причинил вред, лучше признать конкретно, что сделал, без оправданий, и предложить исправить то, что ещё можно. "
                    "Не требуй немедленного прощения: человеку может понадобиться время.")
        if money:
            return ("Сначала выпиши обязательные расходы и ближайшие платежи, затем сравни их с гарантированными доходами. "
                    "На время убери необязательные покупки и не закрывай старый долг новым, пока не понятны проценты и сроки. "
                    "Если уже грозит просрочка, заранее свяжись с тем, кому должен, и уточни доступные варианты.")
        if fatigue:
            return ("Не пытайся компенсировать истощение ещё большим усилием. На сегодня оставь только действительно срочное, остальное перенеси; "
                    "поешь, выпей воды и дай себе нормальный сон. Если усталость держится неделями или мешает обычной жизни, стоит обсудить её с врачом.")
        if work:
            return ("Раздели работу на результат и следующий физически выполнимый шаг. Выбери одну задачу на ближайшие 15 минут, "
                    "убери отвлекающее и не пытайся одновременно закрыть весь список. Если срок нереален, предупреди об этом заранее и предложи конкретный новый срок.")
        return ("Я бы не принимал решение на одном раздражении или страхе. Выпиши, чего ты хочешь добиться, что реально зависит от тебя и какой самый безопасный первый шаг. "
                "Если цена ошибки велика, сначала собери недостающие факты.")
    return None
