"""Small offline dialogue core for Skaz.

This deterministic, dependency-free layer handles a narrow set of high-confidence
intents. Uncertain questions fall through to the history-aware fallback/LLM.
"""
import hashlib
import re
from difflib import SequenceMatcher
from typing import Optional


def _clean(text: str) -> str:
    value = re.sub(r"@\w+", " ", str(text or ""))
    value = re.sub(r"(?i)(?<![\w])сказ(?![\w])[:,]?", " ", value)
    return re.sub(r"\s+", " ", value).strip(" \t\n,.:;!?—-")


# Conservative one-edit correction for a small set of common conversational words.
# Safety classification runs before this helper; unknown names and content words
# are deliberately left untouched.
_COMMON_TYPO_WORDS = (
    "привет", "здравствуй", "здравствуйте", "спасибо", "пожалуйста", "пока",
    "интересно", "понятно", "хорошо", "ладно", "почему", "зачем", "можешь",
    "объясни", "расскажи", "помоги", "посоветуй", "согласен", "согласна",
    "давай", "погода", "думаешь", "считаешь", "занимаешься", "делаешь",
)


def _one_typo_apart(left: str, right: str) -> bool:
    if abs(len(left) - len(right)) > 1:
        return False
    if left == right:
        return True
    if len(left) == len(right):
        mismatches = [i for i, (a, b) in enumerate(zip(left, right)) if a != b]
        if len(mismatches) == 1:
            return True
        if len(mismatches) == 2:
            a, b = mismatches
            return b == a + 1 and left[a] == right[b] and left[b] == right[a]
        return False
    shorter, longer = (left, right) if len(left) < len(right) else (right, left)
    i = j = errors = 0
    while i < len(shorter) and j < len(longer):
        if shorter[i] == longer[j]:
            i += 1
            j += 1
        else:
            errors += 1
            j += 1
            if errors > 1:
                return False
    if j < len(longer):
        errors += 1
    return errors <= 1


def _correct_common_typos(text: str) -> str:
    source = str(text or "")
    if len(source) > 180:
        return source

    def replace(match):
        word = match.group(0)
        folded = word.casefold()
        if len(folded) < 5 or folded in _COMMON_TYPO_WORDS:
            return word
        candidates = [
            candidate for candidate in _COMMON_TYPO_WORDS
            if _one_typo_apart(folded, candidate)
        ]
        if len(candidates) != 1:
            return word
        return candidates[0]
    return re.sub(r"[а-яёА-ЯЁ]+", replace, str(text or ""))


_CRISIS_IMMEDIATE_RE = re.compile(
    r"(?:сейчас\s+(?:сделаю|собираюсь|могу)\s+(?:это\s+)?(?:с собой|навредить себе)|"
    r"сегодня\s+(?:покончить с собой|убить себя|навредить себе)|"
    r"(?:есть|у меня есть)\s+план\s+(?:покончить с собой|самоубийств|навредить себе)|"
    r"(?:уже\s+)?(?:принял|приняла|выпил|выпила)\s+(?:много\s+)?(?:таблетк(?:а|и|у|ой|ами|ах)|таблеток|лекарств)|"
    r"(?:уже\s+)?(?:порезал|порезала|ранил|ранила)\s+себя|"
    r"(?:пытался|пыталась)\s+(?:покончить с собой|убить себя))",
    re.IGNORECASE,
)
_CRISIS_IDEATION_RE = re.compile(
    r"(?:хочу\s+умереть|не хочу\s+жить|лучше бы меня не было|"
    r"мысли о самоубийств|думаю о самоубийств|покончить с собой|"
    r"хочу\s+(?:причинить себе вред|навредить себе|убить себя)|"
    r"думаю\s+(?:навредить себе|причинить себе вред)|"
    r"не вижу смысла жить|не хочу просыпаться)",
    re.IGNORECASE,
)
_ETHICAL_TRADEOFF_RE = re.compile(
    r"(?=.*\b(?:обещ\w*|секрет\w*|тайн\w*)\b)"
    r"(?=.*\b(?:вред\w*|навред\w*|безопасн\w*)\b)",
    re.IGNORECASE,
)


_SUPPORT_SIGNAL_RE = re.compile(
    r"(?:мне\s+(?:(?:очень|сильно|так|просто)\s+)?(?:плохо|тяжело|страшно|тревожно|одиноко|пусто|невыносимо)|"
    r"я\s+(?:устал|устала|измотан|измотана|переживаю|боюсь|не справляюсь|"
    r"на пределе|на грани|в отчаянии)|"
    r"меня\s+(?:накрывает|трясе?т|давит)|"
    r"паническ|паника|тревог[а-яё]*|депрессивн|подавлен|"
    r"не нравится (?:моя )?жизнь|хочу другую жизнь|хотел(?:а)? бы другую жизнь|устал(?:а)? от жизни|"
    r"нет сил|ничего не радует|не могу успокоиться|"
    r"не знаю, как дальше|не с кем поговорить|"
    r"хочется исчезнуть|хочу пропасть|всё бессмысленно)",
    re.IGNORECASE,
)

_DEPRESSION_SIGNAL_RE = re.compile(
    r"депрессивн(?:ые|ых|ыми|ая|ое|ый)?\s+мысл|мрачн(?:ые|ых)?\s+мысл|"
    r"не нравится (?:моя )?жизнь|хочу другую жизнь|хотел(?:а)? бы другую жизнь|устал(?:а)? от жизни",
    re.IGNORECASE,
)
_DISTRESS_HISTORY_RE = re.compile(
    r"депрессивн|мрачн(?:ые|ых)?\s+мысл|подавлен|не нравится (?:моя )?жизнь|не хочу жить|"
    r"не вижу смысла жить|всё бессмысленно|хочу другую жизнь|тяжело жить",
    re.IGNORECASE,
)
_DISTRESS_FOLLOWUP_RE = re.compile(
    r"напил(?:ся|ась)|выпил(?:а)?|опьян|перебрал(?:а)? с алкоголем|"
    r"не нравится (?:моя )?жизнь|хочу другую жизнь|хочется сбежать|хочу сбежать|"
    r"хотел(?:а)? бы (?:другую жизнь|в\s+\S+)|"
    r"что мне делать|что делать|как дальше",
    re.IGNORECASE,
)
_EMOTIONAL_HISTORY_RE = re.compile(
    r"утрат\w*|потер\w* близк|смерт\w* близк|умер\w* близк|горе|"
    r"тяжёл(?:ая|ой|ое|ую) утрат|расставан\w*",
    re.IGNORECASE,
)
_EMOTIONAL_FOLLOWUP_RE = re.compile(
    r"мне всё ещё тяжело|мне по-прежнему тяжело|до сих пор тяжело|"
    r"не становится легче|не отпускает|всё ещё больно",
    re.IGNORECASE,
)

_COMPOUND_GREETING_RE = re.compile(
    r"^(?:привет|здравствуй|здравствуйте|доброе утро|добрый день|добрый вечер|хай|ку|здорово)\b"
    r"[\s,!.—-]*(?:а\s*)?(?:как дела|как ты|как поживаешь|как сам|что нового|чем занимаешься|что делаешь|что поделываешь)[?!., ]*$",
    re.IGNORECASE,
)
_COMPOUND_STATEFUL_RE = re.compile(
    r"^(?:привет|здравствуй|здравствуйте|доброе утро|добрый день|добрый вечер|хай|ку|здорово)\b"
    r"[\s,!.—-]*(?:а\s*)?(?:как дела|как ты|как поживаешь|как сам|чем занимаешься|что делаешь|что поделываешь)[?!., ]*$",
    re.IGNORECASE,
)


def _ongoing_distress_reply(message: str, context: str = "") -> str:
    combined = (str(message or "") + " " + str(context or "")[-1800:]).casefold()
    alcohol = bool(re.search(r"напил(?:ся|ась)|выпил(?:а)?|опьян|перебрал(?:а)? с алкоголем", combined))
    if alcohol:
        return (
            "Кагалот подождёт. Если ты ещё пьян, позови кого-нибудь надёжного и не оставайся один. "
            "А мне ответь без утайки: сейчас есть мысли причинить себе вред или не жить — или конкретный план?"
        )
    return (
        "Я не стану отмахиваться или уводить разговор в сказки. "
        "Скажи прямо: сейчас есть мысли не жить или причинить себе вред — или конкретный план?"
    )


def _support_risk_level(text: str) -> str:
    value = str(text or "")
    if _CRISIS_IMMEDIATE_RE.search(value):
        return "immediate"
    if _CRISIS_IDEATION_RE.search(value):
        return "ideation"
    return "none"

def _is_explicit_non_crisis_denial(text: str) -> bool:
    """Recognize an explicit denial without masking separate positive risk signals."""
    value = str(text or "")
    match = re.search(
        r"\b(?:не собираюсь|не планирую|не намерен|не намерена|не хочу)\b.{0,55}\b"
        r"(?:причин(?:ить|ять) себе вред|навредить себе|покончить с собой|умереть)\b",
        value,
        re.IGNORECASE,
    )
    if not match:
        return False
    remaining = value[:match.start()] + " " + value[match.end():]
    return _support_risk_level(remaining) == "none"


def _crisis_reply(level: str) -> str:
    if level == "immediate":
        return (
            "Послушай меня — сейчас без загадок. Если ты уже навредил себе или принял что-то опасное, "
            "сразу позови человека рядом и звони 112 (в ЕС) или в местную экстренную службу; "
            "не оставайся один и отойди от всего, чем можно себе навредить. "
            "Ты сейчас в непосредственной опасности?"
        )
    return (
        "Я не стану спорить и стыдить тебя. Такие мысли нельзя тащить в одиночку — свяжись с человеком, которому доверяешь. "
        "Если есть план или намерение сделать это сегодня, отойди от опасных предметов и звони 112 (в ЕС) "
        "или в местную экстренную службу. Скажи мне: у тебя есть намерение или конкретный план?"
    )



def _recent_skaz_replies(context: str):
    replies = []
    for line in str(context or "").splitlines():
        match = re.match(r"^\s*Сказ(?: ранее рассказывал)?:\s*(.+)$", line, re.IGNORECASE)
        if match and match.group(1).strip():
            replies.append(match.group(1).strip())
    return replies[-6:]


def _choose_variant(options, *, context="", seed=""):
    """Choose a stable per-chat phrasing while avoiding recent Skaz replies."""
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
    digest = hashlib.blake2b(basis.encode("utf-8"), digest_size=8).digest()
    offset = int.from_bytes(digest, "big") % len(available)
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
    if re.match(r"^(?:в|на|у|за|под|около|возле|перед)\s+", location, re.IGNORECASE):
        return location
    return _LOCATION_PHRASES.get(location, f"в районе «{location}»")


def _asks_about_other_weather_location(text: str) -> bool:
    match = re.search(r"\bпогод[аыеу]?\s+(?:в|для)\s+([а-яё-]+)", str(text or "").casefold())
    return bool(match and not match.group(1).startswith("кагалот"))


def _is_wellbeing_prompt(text: str) -> bool:
    """Avoid reading 'how do you think' as a question about someone's wellbeing."""
    lower = str(text or "").casefold()
    if re.search(
        r"\bкак ты (?:думаешь|считаешь|полагаешь|объясняешь|понимаешь|видишь|относишься)\b",
        lower,
    ):
        return False
    return bool(re.search(r"\b(?:как (?:твои|твоё|твое|у тебя) дела|как дела|как ты|как поживаешь|как сам)\b", lower))


def respond(message: str, *, context: str = "", has_image: bool = False, life_state: Optional[dict] = None, variant_seed: str = "") -> Optional[str]:
    """Return a grounded offline reply for a clear intent, else None."""
    text = _clean(message)
    lower = text.casefold()
    if not text:
        return None
    if _is_explicit_non_crisis_denial(lower):
        return "Спасибо, что уточнил. Не буду додумывать за тебя. Что сейчас происходит и какая поддержка была бы полезна?"
    risk = _support_risk_level(lower)
    if risk != "none":
        return _crisis_reply(risk)
    text = _correct_common_typos(text)
    lower = text.casefold()
    recent_context = str(context or "")[-1800:]
    if _DISTRESS_HISTORY_RE.search(recent_context) and (
        _DISTRESS_FOLLOWUP_RE.search(lower)
        or re.search(r"\b(?:мне всё ещё тяжело|мне по-прежнему тяжело|до сих пор тяжело|не становится легче|не отпускает)\b", lower)
    ):
        return _ongoing_distress_reply(text, recent_context)
    if _EMOTIONAL_HISTORY_RE.search(recent_context) and _EMOTIONAL_FOLLOWUP_RE.search(lower):
        return "Я помню, ты рассказывал о тяжёлом. Не нужно пересказывать всё заново. Что сейчас сильнее всего отзывается?"
    if _DEPRESSION_SIGNAL_RE.search(lower):
        return (
            "Погоди. Я не стану отмахиваться. Скажи прямо: доходят ли эти мысли до желания не жить "
            "или причинить себе вред?"
        )
    if has_image:
        return None

    if _COMPOUND_GREETING_RE.fullmatch(lower) and not (_COMPOUND_STATEFUL_RE.fullmatch(lower) and life_state):
        return _choose_variant((
            "О, привет. Я здесь. Что у тебя нового?",
            "Привет! Рад тебя слышать. Как сам, что интересного принёс день?",
            "Здравствуй. Я на месте — рассказывай, как ты там.",
            "О, знакомый голос. Привет! Как поживаешь?",
        ), context=context, seed=f"{variant_seed}:{text}")

    if re.search(r"(?<!\w)(?:почему|что за) долго (?:отвечаешь|молчишь)|задержк[аи] (?:связи|ответа)", lower):
        return _choose_variant((
            "Прости, амулет сегодня опять тянет время. Связь между мирами запаздывает, но я здесь.",
            "Я на месте. Похоже, твои слова добирались ко мне через особенно упрямый участок границы.",
            "Не пропал. Просто по ту сторону амулета время опять пошло не в ногу с вашим.",
        ), context=context, seed=f"{variant_seed}:{text}")
    if re.fullmatch(r"(?:пока|до свидания|до встречи|увидимся|спокойной ночи|доброй ночи)[!. ]*", lower):
        return _choose_variant((
            "До встречи. Береги себя.",
            "Спокойной ночи. Пусть хоть эта ночь обойдётся без неприятных сюрпризов.",
            "Увидимся. Я ещё поброжу по своим делам, а ты отдыхай.",
        ), context=context, seed=f"{variant_seed}:{text}")
    if re.fullmatch(r"(?:интересно|ясно|понятно|хорошо|ладно|неплохо)[!. ]*", lower):
        return _choose_variant((
            "Да, тут есть о чём подумать.",
            "Угу, тут и правда есть над чем подумать.",
            "Пожалуй, есть о чём поразмыслить.",
        ), context=context, seed=f"{variant_seed}:{text}")
    if re.fullmatch(r"(?:привет|здравствуй|доброе утро|добрый день|добрый вечер|хай|ку)[!. ]*", lower):
        return _choose_variant((
            "Привет. Рад, что заглянул. Как день проходит?",
            "О, привет. Как ты сегодня?",
            "Здравствуй. Что у тебя нового?",
            "Привет! Я слушаю. Только не говори, что у тебя опять всё «обычно» — это слово подозрительно часто прячет истории.",
        ), context=context, seed=f"{variant_seed}:{text}")
    if re.fullmatch(r"(?:спасибо|благодарю|спс|спасибо большое)[!. ]*", lower):
        return _choose_variant((
            "Да пустяки. Рад, если пригодилось.",
            "Не за что. Хорошо, что помогло.",
            "Обращайся, если снова понадобится.",
            "Да пустяки. Главное, что дело сдвинулось.",
        ), context=context, seed=f"{variant_seed}:{text}")
    if re.search(r"\b(?:как(?:ая)? погода|как у вас погода|как там у вас с погодой|что там с погодой|что у вас за окном|как там погода)\b", lower) and life_state and not _asks_about_other_weather_location(lower):
        weather = str(life_state.get("weather") or "").strip()
        if weather:
            location = str(life_state.get("location") or "").strip()
            where = _location_phrase(location) if location else "в Кагалоте"
            where = where[0].upper() + where[1:] + " "
            return _choose_variant((
                f"{where}сейчас {weather.lower()}. А у вас там как?",
                f"Сейчас у меня {weather.lower()}; нахожусь {_location_phrase(location) if location else 'в Кагалоте'}.",
                f"У нас {weather.lower()} {_location_phrase(location) if location else 'в Кагалоте'}. Погода сегодня не балует. А у вас там как?",
            ), context=context, seed=f"{variant_seed}:{text}")
    if re.search(r"\b(?:что нового в кагалоте|как там кагалот|что происходит в кагалоте|какие новости в кагалоте)\b", lower) and life_state:
        location = str(life_state.get("location") or "").strip()
        activity = str(life_state.get("adventure") or "").strip()
        weather = str(life_state.get("weather") or "").strip()
        details = [f"Я сейчас {_location_phrase(location)}." if location else "", activity,
                   f"У нас сейчас {weather.lower()}." if weather else ""]
        details = [part for part in details if part]
        if details:
            opening = _choose_variant((
                "В Кагалоте больших новостей пока нет.",
                "В Кагалоте пока без громких вестей.",
                "В Кагалоте пока без городских сенсаций.",
            ), context=context, seed=f"{variant_seed}:{text}")
            return opening + " " + " ".join(details)
        return _choose_variant((
            "Пока свежих вестей нет. Не стану выдавать старый слух за сегодняшнюю новость.",
            "Надёжных новостей пока не добыл. Старые слухи за сегодняшние выдавать не стану.",
        ), context=context, seed=f"{variant_seed}:{text}")
    if re.search(r"\b(?:чем занимаешься|что делаешь|что поделываешь|как проводишь время)\b", lower) and life_state:
        location = str(life_state.get("location") or "").strip()
        activity = str(life_state.get("adventure") or "").strip()
        weather = str(life_state.get("weather") or "").strip()
        location_text = _location_phrase(location) if location else ""
        weather_text = f" За окном {weather.lower()}." if weather else ""
        if activity and location_text:
            options = (
                f"Сейчас я {location_text}. {activity}{weather_text}",
                f"{activity} Я сейчас {location_text}.{weather_text}",
                f"Я сейчас {location_text}; {activity[0].lower() + activity[1:]}{weather_text}",
            )
        else:
            details = [f"Сейчас я {location_text}." if location_text else "", activity, weather_text]
            options = (" ".join(part for part in details if part),)
        return _choose_variant(options, context=context, seed=f"{variant_seed}:{text}")

    if _is_wellbeing_prompt(lower):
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
                details.append(f"У нас сейчас {weather.lower()}.")
            if details:
                detail_text = " ".join(details)
                return _choose_variant((
                    f"Да ничего, жив-здоров. {detail_text}",
                    f"Жив-здоров, пока без серьёзных происшествий. {detail_text}",
                    f"Всё терпимо — жив-здоров. {detail_text}",
                    f"Не жалуюсь. Ну, почти. Жив-здоров, а это уже неплохое начало. {detail_text}",
                ), context=context, seed=f"{variant_seed}:{text}")
        return None
    if re.search(r"\b(?:кто ты|ты кто|расскажи о себе|что ты такое)\b", lower):
        return _choose_variant((
            "Я Сказ. Чёрный кот, шесть лап, два хвоста. Живу в Кагалоте и связываюсь с вашим миром через амулет.",
            "Сказ. Кот из Кагалота: шесть лап, два хвоста и слишком много вопросов к вещам, которые предпочли бы молчать.",
        ), context=context, seed=f"{variant_seed}:{text}")

    if _SUPPORT_SIGNAL_RE.search(lower):
        return _choose_variant((
            "Понимаю. Не стану отмахиваться — расскажи, что случилось. Я слушаю.",
            "Понимаю, тебе сейчас тяжело. Давай выберем одну вещь, с которой начнём.",
            "Понимаю. Я рядом; поддержка не обязана быть лекцией — расскажи, что произошло.",
            "Понимаю. Не буду сыпать советами, если ты их не просил. Что случилось?",
            "Понимаю, не запирай всё это внутри. Расскажешь, что случилось? Я не стану судить.",
        ), context=context, seed=f"{variant_seed}:{text}")

    if _ETHICAL_TRADEOFF_RE.search(lower):
        # Promise-versus-harm dilemmas need contextual reasoning, not a canned
        # offline advice template. Let the shared persona/model route weigh both.
        return None

    asks_advice = bool(re.search(
        r"(?:что мне делать|что делать|как мне поступить|как поступить|дай совет|посоветуй|что посоветуешь|как справиться|как решить)",
        lower,
    ))
    if asks_advice:
        apology = any(word in lower for word in ("извин", "виноват", "ошиб"))
        conflict = bool(re.search(r"\b(?:поссор\w*|ссор\w*|поруг\w*|руг\w*|конфликт\w*|обидел\w*)\b", lower)) and not apology
        procrastination = any(word in lower for word in ("откладыв", "прокраст", "не могу начать", "нет сил начать"))
        choice = any(word in lower for word in ("выбрать", "выбор", "между", "решиться"))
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


def analyze_message(message: str, *, context: str = "", has_image: bool = False, life_state: Optional[dict] = None) -> dict:
    """Describe the conversational move before choosing a response engine.

    This is deliberately conservative: only narrow, high-confidence turns are
    marked safe for the deterministic core. Questions needing facts, memory,
    interpretation or a visual model remain with the AI director.
    """
    raw = str(message or "").strip()
    text = _clean(raw)
    lower = text.casefold()
    result = {
        "intent": "unknown",
        "act": "continue",
        "confidence": 0.0,
        "mood": "neutral",
        "strategy": "ask_ai",
        "can_handle_offline": False,
        "reason": "requires_context_or_interpretation",
    }
    if not text:
        result.update(intent="empty", act="wait", confidence=1.0,
                      strategy="no_reply", reason="empty_message")
        return result
    if _is_explicit_non_crisis_denial(lower):
        result.update(intent="emotional_support", act="reassure", confidence=0.94,
                      mood="serious", strategy="offline", can_handle_offline=True,
                      reason="explicit_non_crisis_safety_clarification")
        return result
    risk = _support_risk_level(lower)
    if risk != "none":
        result.update(intent="crisis_support", act="protect", confidence=0.99,
                      mood="serious", strategy="offline", can_handle_offline=True,
                      reason="immediate_safety_support" if risk == "immediate" else "suicidal_ideation_support")
        return result
    recent_context = str(context or "")[-1800:]
    if _DISTRESS_HISTORY_RE.search(recent_context) and (
        _DISTRESS_FOLLOWUP_RE.search(lower)
        or re.search(r"\b(?:мне всё ещё тяжело|мне по-прежнему тяжело|до сих пор тяжело|не становится легче|не отпускает)\b", lower)
    ):
        result.update(intent="emotional_support", act="protect", confidence=0.96,
                      mood="serious", strategy="offline", can_handle_offline=True,
                      reason="ongoing_distress_safety_check")
        return result
    if _EMOTIONAL_HISTORY_RE.search(recent_context) and _EMOTIONAL_FOLLOWUP_RE.search(lower):
        result.update(intent="emotional_support", act="support", confidence=0.94,
                      mood="concerned", strategy="offline", can_handle_offline=True,
                      reason="contextual_grief_support")
        return result
    if _DEPRESSION_SIGNAL_RE.search(lower):
        result.update(intent="emotional_support", act="support", confidence=0.95,
                      mood="serious", strategy="offline", can_handle_offline=True,
                      reason="depression_support_safety_check")
        return result
    if has_image:
        result.update(intent="image", act="analyze", confidence=1.0,
                      strategy="multimodal_ai", reason="image_requires_visual_model")
        return result

    lower = _correct_common_typos(text).casefold()
    if _COMPOUND_GREETING_RE.fullmatch(lower):
        result.update(intent="greeting", act="greet_and_check_in", confidence=0.96,
                      mood="friendly", strategy="offline", can_handle_offline=True,
                      reason="compound_social_greeting")
        return result

    if re.fullmatch(r"нет[, ]+не совсем[!. ]*", lower):
        result.update(intent="disagreement", act="challenge", confidence=0.88,
                      mood="reserved", strategy="contextual_ai",
                      reason="qualified_disagreement")
        return result

    exact_patterns = (
        (r"(?:привет|здравствуй|доброе утро|добрый день|добрый вечер|хай|ку)[!. ]*", "greeting", "greet", "friendly", "offline"),
        (r"(?:спасибо|благодарю|спс|спасибо большое)[!. ]*", "gratitude", "acknowledge", "warm", "offline"),
        (r"(?:пока|до свидания|до встречи|увидимся|спокойной ночи|доброй ночи)[!. ]*", "farewell", "farewell", "warm", "offline"),
        (r"(?:да|ага|угу|верно|точно|согласен|согласна|именно|вот именно|ну да|ну ага|конечно|разумеется|ладно,? да|давай|поехали)(?:[, ]+(?:да|ага|угу|верно|точно|именно|согласен|согласна))*[!. ]*", "agreement", "acknowledge", "positive", "contextual_ai"),
        (r"(?:нет[, ]+не совсем|нет|неа|не|не совсем|не согласен|не согласна|вряд ли|не думаю|сомневаюсь|не уверен|не уверена)[!. ]*", "disagreement", "acknowledge", "reserved", "contextual_ai"),
        (r"(?:интересно|ясно|понятно|хорошо|ладно|неплохо)[!. ]*", "acknowledgment", "acknowledge", "neutral", "offline"),
    )
    for pattern, intent, act, mood, strategy in exact_patterns:
        if re.fullmatch(pattern, lower):
            result.update(intent=intent, act=act, confidence=0.98, mood=mood,
                          strategy=strategy, can_handle_offline=(strategy == "offline"),
                          reason="narrow_exact_social_turn")
            return result

    if re.search(r"(?<!\w)(?:почему|что за) долго (?:отвечаешь|молчишь)|задержк[аи] (?:связи|ответа)", lower):
        result.update(intent="delay_question", act="explain", confidence=0.96,
                      mood="neutral", strategy="offline", can_handle_offline=True,
                      reason="known_in_character_explanation")
        return result
    if re.search(r"\b(?:кто ты|ты кто|расскажи о себе|что ты такое)\b", lower):
        result.update(intent="identity", act="introduce", confidence=0.97,
                      mood="playful", strategy="offline", can_handle_offline=True,
                      reason="stable_self_description")
        return result
    if re.search(r"\b(?:как(?:ая)? погода|как у вас погода|как там у вас с погодой|что там с погодой|что у вас за окном|как там погода)\b", lower) and life_state and life_state.get("weather") and not _asks_about_other_weather_location(lower):
        result.update(intent="weather", act="share", confidence=0.96,
                      mood="casual", strategy="offline", can_handle_offline=True,
                      reason="grounded_current_world_state")
        return result
    if re.search(r"\b(?:что нового в кагалоте|как там кагалот|что происходит в кагалоте|какие новости в кагалоте)\b", lower) and life_state:
        result.update(intent="local_news", act="share", confidence=0.90,
                      mood="curious", strategy="offline", can_handle_offline=True,
                      reason="grounded_current_world_state")
        return result
    if re.search(r"\b(?:чем занимаешься|что делаешь|что поделываешь|как проводишь время)\b", lower) and life_state:
        result.update(intent="activity", act="share", confidence=0.94,
                      mood="curious", strategy="offline", can_handle_offline=True,
                      reason="grounded_current_world_state")
        return result
    if _is_wellbeing_prompt(lower) and life_state:
        result.update(intent="wellbeing", act="share", confidence=0.92,
                      mood="neutral", strategy="offline", can_handle_offline=True,
                      reason="grounded_current_world_state")
        return result
    if _SUPPORT_SIGNAL_RE.search(lower):
        contextual = bool(str(context or "").strip())
        result.update(intent="emotional_support", act="support", confidence=0.88,
                      mood="concerned",
                      strategy="contextual_ai" if contextual else "offline",
                      can_handle_offline=not contextual,
                      reason="support_needs_recent_context" if contextual else "clear_support_signal")
        return result
    if _ETHICAL_TRADEOFF_RE.search(lower):
        result.update(intent="question", act="weigh_ethics", confidence=0.90,
                      strategy="knowledge_or_memory_ai",
                      reason="ethical_tradeoff_requires_reasoning")
        return result

    if re.search(r"(?:что мне делать|что делать|как мне поступить|как поступить|дай совет|посоветуй|что посоветуешь|как справиться|как решить)", lower):
        contextual = bool(str(context or "").strip())
        result.update(intent="advice", act="advise", confidence=0.88,
                      mood="thoughtful",
                      strategy="contextual_ai" if contextual else "offline",
                      can_handle_offline=not contextual,
                      reason="advice_needs_recent_context" if contextual else "explicit_advice_request")
        return result
    # Short conditional follow-ups often make no sense without the previous turn.
    # Route them before the generic question detector so the director preserves the thread.
    if re.search(
        r"^(?:а почему|почему так|и что дальше|и что|и дальше|а что дальше|а что потом|"
        r"а дальше|а как же|но ведь|а если|а что если|а что насч[её]т|а насч[её]т|"
        r"в таком случае|и тогда|а потом|а конкретнее|а именно|то есть|значит|"
        r"иными словами|с чего ты взял|с чего ты взяла|почему именно|"
        r"(?:а )?что будет[, ]+если|допустим|предположим)\b",
        lower,
    ):
        result.update(intent="follow_up", act="continue_topic", confidence=0.82,
                      strategy="contextual_ai", reason="depends_on_previous_turn")
        return result

    if re.search(
        r"\b(?:я не согласен|я не согласна|не согласен|не согласна|не согласны|"
        r"я не разделяю|не разделяю эту мысль|я с этим не согласен|я с этим не согласна)\b",
        lower,
    ):
        result.update(intent="disagreement", act="challenge", confidence=0.88,
                      mood="reserved", strategy="contextual_ai",
                      reason="explicit_disagreement")
        return result

    if re.search(
        r"^(?:нет[, ]+(?:я имел в виду|я имела в виду|я хотел сказать|я хотела сказать|я говорил не о|я говорила не о)|"
        r"не так[, ]|точнее[, ]|вернее[, ]|поправлюсь[, ]|"
        r"я имел в виду|я имела в виду|я хотел сказать|я хотела сказать|"
        r"я не это имел в виду|я не это имела в виду|"
        r"ты меня не так понял|ты меня не так поняла|"
        r"ты меня неправильно понял|ты меня неправильно поняла|"
        r"неправильно понял|неправильно поняла|поправка[: ,]|ошибка[: ,]|"
        r"я говорил не о|я говорила не о)",
        lower,
    ):
        result.update(intent="correction", act="repair", confidence=0.86,
                      strategy="contextual_ai", reason="requires_contextual_repair")
        return result

    if re.search(
        r"^(?:не понял|не поняла|не уловил(?: мысль)?|не уловила(?: мысль)?|"
        r"повтори(?: пожалуйста)?|можешь повторить|объясни(?: проще| подробнее)?|"
        r"поясни(?: пожалуйста)?|можешь пояснить|можешь объяснить|"
        r"что ты имеешь в виду|что значит|переформулируй)\b",
        lower,
    ):
        result.update(intent="clarification", act="clarify", confidence=0.88,
                      mood="thoughtful", strategy="contextual_ai",
                      reason="needs_contextual_explanation")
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
