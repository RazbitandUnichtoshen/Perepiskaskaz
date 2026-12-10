"""Storage-aware Telegram fallback replies for Skaz.

This module owns only the last-resort reply policy used when the AI provider fails.
It does not own message routing, persistence, or the main dialogue director.
Storage callbacks are injected by bot.py so this module stays easy to test.
"""
import difflib
import logging
import re

from core_engine import _is_wellbeing_prompt, analyze_message, respond as core_respond

log = logging.getLogger("chronicle")

_REFLECTIVE_TOPICS = (
    (
        re.compile(r"смысл жизни|смысл существования|зачем мы жив[её]м|для чего мы жив[её]м", re.IGNORECASE),
        (
            "Не думаю, что у жизни есть одна готовая цель, спрятанная где-то под камнем. Иногда смысл складывается из того, кому ты нужен, что тебе дорого и что ты решил не бросать. Не слишком торжественно, зато честно.",
            "Я бы не стал искать одну формулу на всех. Для одного смысл — в людях, для другого — в деле, для третьего — в том, чтобы однажды проснуться и больше не бояться вчерашнего дня. И это не обязано быть навсегда.",
            "Пожалуй, смысл не столько находят, сколько собирают: из привязанностей, любопытства, ответственности и маленьких вещей, которые почему-то нельзя бросить. У каждого выходит своя конструкция.",
        ),
    ),
    (
        re.compile(r"свобод[аы]|свободной воли|предопределени|судьб[аы]", re.IGNORECASE),
        (
            "Полной свободы, пожалуй, не бывает: многое нам достаётся без спроса. Но остаётся выбор, что делать с тем, что досталось. Иногда он маленький, зато настоящий.",
            "Если обстоятельства задают нам часть дороги, это ещё не значит, что они выбирают каждый шаг. Свобода может быть не в отсутствии границ, а в том, как ты с ними обходишься.",
        ),
    ),
    (
        re.compile(r"правд[аы]|честност[ьи]|милосерди[ея]|лож[ьи]", re.IGNORECASE),
        (
            "Я бы не ставил правду и милосердие по разным углам. Правду можно сказать без желания ранить, а мягкая ложь иногда лишь откладывает беду. Важны и слова, и то, зачем ты их произносишь.",
            "Правда нужна, но это не даёт права швырять её в лицо. И доброта не обязана означать обман. Самое трудное — не выбирать удобную крайность.",
        ),
    ),
    (
        re.compile(r"люди меняются|человек меняется|человек(?:у)?\s+(?:измениться|меняться)|природ[аы] человека|что делает человека|добро и зло", re.IGNORECASE),
        (
            "Люди меняются, да. Но не от одного обещания и не по щелчку. Я бы смотрел не на то, как человек себя назвал, а на то, что он делает снова и снова, особенно когда никто не смотрит.",
            "Не уверен, что у человека есть одна неизменная сердцевина. Но привычки, память и поступки оставляют след; даже меняясь, мы не становимся совершенно чужими себе за одну ночь.",
        ),
    ),
    (
        re.compile(r"время лечит|что такое время|время существует|почему время|память делает нас|прошлое определяет", re.IGNORECASE),
        (
            "Время само по себе не лечит. Оно иногда даёт расстояние, чтобы рана перестала занимать весь обзор. А дальше уже важно, что человек делает с этим расстоянием.",
            "Мне кажется, время заметнее всего по переменам: то, что вчера казалось огромным, однажды помещается в короткое воспоминание. Но это не значит, что оно стало неважным.",
        ),
    ),
    (
        re.compile(r"истори[яи]|прошлое учит|память поколений", re.IGNORECASE),
        (
            "История сама никого не учит. Она оставляет следы, а люди уже решают — смотреть на них или снова наступать в ту же яму. И у каждого поколения своя любимая яма, что особенно досадно.",
            "Прошлое не выдаёт готовых инструкций. Но оно показывает, к чему приводят некоторые решения, если не отворачиваться от неприятных частей рассказа.",
        ),
    ),
    (
        re.compile(r"дружб[аы]|довер[иея]|предательств[оа]|верност[ьи]", re.IGNORECASE),
        (
            "Доверие, по-моему, не стеклянная чашка, которую нельзя уронить. Важнее, что человек делает после ошибки: признаёт её, исправляет, старается не повторять. Но и требовать доверия обратно по щелчку он не может.",
            "Одна ошибка не всегда отменяет дружбу. Но делать вид, будто ничего не случилось, тоже странно. Я бы смотрел на поступки после неё — они говорят больше красивых извинений.",
        ),
    ),
    (
        re.compile(r"обещани[ея]|ответственност[ьи]|обязательств[оа]", re.IGNORECASE),
        (
            "Обещание — не украшение речи. Если сказал, что сделаешь, другой человек начинает на это рассчитывать. А если не выходит, честнее предупредить заранее, чем исчезнуть за ближайшим углом.",
            "Не всякое обещание можно выполнить: обстоятельства меняются. Но можно не прятаться, когда что-то пошло не так. Ответственность начинается хотя бы с честного предупреждения.",
        ),
    ),
    (
        re.compile(r"любопытств[оа]|любопытн[оа]|\bзнани[ея]\b|\bпознани[ея]\b|учитьс[я]", re.IGNORECASE),
        (
            "Любопытство похоже на фонарь: помогает заметить то, мимо чего прошёл бы, но не гарантирует, что за поворотом безопасно. Я всё равно предпочитаю иметь фонарь, только иногда стоит смотреть под лапы.",
            "Любопытство не всегда делает мир проще. Зато после него хотя бы понимаешь, какие вопросы задавать. А это уже неплохой инструмент — лучше, чем уверенно тыкать пальцем в темноту.",
        ),
    ),
    (
        re.compile(r"смел\w*|страх[ауы]?|трусост[ьи]", re.IGNORECASE),
        (
            "Смелость не означает, что тебе не страшно. Иногда это просто решение не отдавать страху всё управление. Но если опасность можно обойти, я предпочту обойти — героизм плохо сушит промокший плащ.",
            "Смелость иногда начинается с паузы: страх бывает полезным предупреждением, а бывает старой привычкой, которая срабатывает раньше мысли. Я бы сначала выяснил, от чего он пытается уберечь, а потом уже решал, слушаться ли его.",
        ),
    ),
    (
        re.compile(r"памят[ьи]|воспоминани[ея]|забыв[а-яё]*", re.IGNORECASE),
        (
            "Память — не аккуратный архив. Иногда она сохраняет запах дождя, но теряет дату; иногда уверенно дорисовывает то, чего не было. Поэтому важные вещи я предпочитаю сверять с записями и источниками.",
            "Если память ошибается, это не значит, что всё пережитое ничего не стоит. Просто воспоминание и доказательство — не одно и то же. Старую карту тоже полезно сверять с местностью.",
        ),
    ),
    (
        re.compile(r"справедлив[а-яё]*|несправедлив[а-яё]*|равноправ[а-яё]*", re.IGNORECASE),
        (
            "Справедливость не всегда означает одинаковое обращение: обстоятельства у людей бывают разными. Но любое исключение нужно объяснять, иначе оно быстро превращается в любимчиков и произвол.",
            "Я бы искал правило, которое можно объяснить обеим сторонам. Не обязательно всем дать одно и то же; важно, чтобы различие не было удобной маской для чьей-то прихоти.",
        ),
    ),
    (
        re.compile(r"красот[аыеу]|искусств[оа]|стих[а-яё]*|картин[аыеу]", re.IGNORECASE),
        (
            "Красота не всегда в симметрии или аккуратности. Иногда взгляд цепляется за одну странную деталь, иногда — за то, что художник оставил недосказанным. Я бы спросил не только «красиво ли?», но и «что после этого осталось в голове?».",
            "Искусство не обязано чинить крышу или варить суп. Иногда оно помогает заметить то, для чего в обычной речи не хватает слов. Польза у него бывает не сразу измеримая, но от этого не обязательно пустая.",
        ),
    ),
    (
        re.compile(r"сознани[ея]|разум|душ[аеи]|что делает нас живыми", re.IGNORECASE),
        (
            "До конца заглянуть в чужое сознание нельзя — даже человеческое. Мы судим по словам, поступкам, реакции на мир и способности учиться. Это не абсолютное доказательство, но веская причина относиться к другому бережно.",
            "Слово «сознание» кажется простым, пока не попробуешь объяснить, что именно оно означает. Я бы не путал умение рассуждать с полным ответом на вопрос о внутреннем опыте.",
        ),
    ),
    (
        re.compile(r"искусств[оа]|красот[аы]|музык[аеу]|творчеств[оа]", re.IGNORECASE),
        (
            "Не всякая полезная вещь обязана чинить крышу. Иногда музыка или картина помогают заметить то, для чего в обычной речи не хватает слов. Польза не всегда помещается в ящик с инструментами.",
            "Искусство, по-моему, не обязано давать ответ. Иногда оно хорошо тем, что задаёт вопрос, от которого ты до этого ловко отворачивался.",
        ),
    ),
)


def _reflective_fallback(query, choose):
    """Offer a bounded personal reflection only for clearly philosophical prompts."""
    lowered = str(query or "").casefold()
    invitation = re.search(
        r"как ты думаешь|как считаешь|по-твоему|что думаешь|тво[её] мнение|"
        r"что важнее|можно ли считать|в ч[её]м смысл|что такое|что значит|зачем (?:людям|человеку)|"
        r"чему учит|учит ли|почему|что для тебя|можно ли доверять|"
        r"хорошо или опасно|хорошо или плохо|что остаётся|как относишься|"
        r"что делает|как отличить|справедливо ли|ли всегда|"
        r"\b(?:это ли|разве|может ли|всегда ли|бывает ли|значит ли|обязательно ли)\\b|\\?$",
        lowered,
    )
    if not invitation:
        return None
    for pattern, options in _REFLECTIVE_TOPICS:
        if pattern.search(lowered):
            return choose(options)
    return None


def _fallback_variant(options, *, chat_id, seed=None, content="", context_text="", user_id=None, get_skaz_diary_fn=None):
    """Avoid reusing recent fallback replies without crossing a participant's memory boundary."""
    recent = []
    for line in str(context_text or "").splitlines():
        match = re.match(r"^\s*Сказ(?: ранее рассказывал)?:\s*(.+)$", line, re.IGNORECASE)
        if match and match.group(1).strip():
            recent.append(match.group(1).strip())
    if user_id is not None and get_skaz_diary_fn is not None:
        try:
            recent.extend(
                item.get("reply", "") for item in get_skaz_diary_fn(chat_id, limit=8, user_id=user_id)
                if item.get("reply")
            )
        except Exception:
            log.debug("Could not read recent replies for fallback variation", exc_info=True)
    recent = recent[-8:]
    def normalized(value):
        return " ".join(re.findall(r"[а-яёa-z0-9]+", str(value or "").casefold()))
    def repeats(candidate, previous):
        left, right = normalized(candidate), normalized(previous)
        if not left or not right:
            return False
        if left == right:
            return True
        left_words, right_words = left.split(), right.split()
        if len(left_words) >= 4 and len(right_words) >= 4 and left_words[:4] == right_words[:4]:
            return True
        return difflib.SequenceMatcher(None, left, right).ratio() >= 0.78
    available = [item for item in options if not any(repeats(item, old) for old in recent)]
    if not available:
        available = list(options)
    basis = f"{chat_id}:{seed or ''}:{content}:{context_text[-180:]}"
    offset = sum((index + 1) * ord(char) for index, char in enumerate(basis)) % len(available)
    return available[offset]


def ordinary_fallback(chat_id, content, has_image=False, context_text="", mentioned=True, seed=None, life_state=None, user_id=None, *, get_skaz_diary_fn=None, search_messages_fn=None, is_enabled_fn=None):
    """A natural in-character fallback that avoids repeating recent replies."""
    raw = (content or "").strip()
    query = re.sub(r"@\w+", " ", raw)
    query = re.sub(r"(?i)(?<![\w])сказ(?![\w])[:,]?", " ", query).strip(" \t\n,.:;!?—-")
    lowered = query.casefold()
    choose = lambda options: _fallback_variant(
        options, chat_id=chat_id, seed=seed, content=query,
        context_text=context_text, user_id=user_id, get_skaz_diary_fn=get_skaz_diary_fn,
    )
    decision = analyze_message(
        query, context=context_text, has_image=has_image, life_state=life_state,
    )
    recent_skaz = [
        line.strip() for line in re.findall(
            r"(?im)^\s*Сказ(?: ранее рассказывал)?:\s*(.+)$",
            str(context_text or ""),
        ) if line.strip()
    ]
    # Crisis handling always keeps priority in the deterministic safety core.
    if decision.get("intent") == "crisis_support":
        core_answer = core_respond(
            query, context=context_text, has_image=has_image,
            life_state=life_state, variant_seed=str(seed or ""),
        )
        if core_answer is not None:
            return core_answer
    elif context_text and decision.get("intent") == "follow_up" and recent_skaz:
        previous = re.split(r"(?<=[.!?])\s+", recent_skaz[-1])[0][:180]
        if "почему" in lowered:
            return choose((
                f"В прошлый раз я сказал: «{previous}». Но причина пока не подтверждена; не стану выдумывать её ради гладкого ответа.",
                f"Я опирался на то, что уже сказал: «{previous}». Почему именно так — надёжной записи у меня пока нет.",
            ))
        return (
            f"Я помню, где мы остановились: «{previous}». И вижу твой новый вопрос: «{query[:140]}». "
            "Не хочу подменять его догадкой — давай разберём именно эту сторону."
        )
    elif context_text and decision.get("intent") == "correction":
        return choose((
            "А, понял. Я неверно ухватил твою мысль. Поправку принял; дальше буду исходить из неё.",
            "Теперь понял, где свернул не туда. Не стану защищать прежнее прочтение — исправляюсь.",
        ))
    elif context_text and decision.get("intent") == "disagreement":
        return choose((
            "Хорошо, не буду упираться только потому, что уже высказался. Возможно, я поспешил с выводом.",
            "Может быть, я слишком уверенно это сказал. Давай отделим то, что точно известно, от моего предположения.",
        ))
    elif context_text and decision.get("intent") == "agreement":
        if recent_skaz and "?" in recent_skaz[-1]:
            return choose((
                "Понял. Тогда не буду снова гонять тебя по тому же вопросу — продолжим оттуда.",
                "Хорошо, услышал. Не стану повторять вопрос; держу твой ответ в уме.",
            ))
        if not recent_skaz:
            previous_user_lines = [
                line.split(":", 1)[1].strip()
                for line in str(context_text).splitlines()
                if ":" in line and not re.match(r"^\s*Сказ\b", line, re.IGNORECASE)
            ]
            if previous_user_lines:
                previous = previous_user_lines[-1][:110]
                return choose((
                    f"Про «{previous}»? Продолжай, слушаю.",
                    f"Угу. Ты говорил: «{previous}». Я нить держу.",
                ))
        return choose(("Угу, услышал.", "Понял тебя. Держу эту мысль.", "Вот и ладно."))
    elif context_text and decision.get("intent") == "clarification":
        return choose((
            "Похоже, я объяснил туманно. Не хочу повторять ту же формулировку по кругу — попробую сказать иначе.",
            "Да, тут я мог выразиться яснее. Перестрою объяснение, а не стану повторять прежние слова.",
        ))
    elif context_text and decision.get("intent") == "advice":
        return choose((
            "Я помню, ты уже описал ситуацию. Не буду заставлять повторять её заново. Начнём с одного безопасного шага; необратимое решение лучше не принимать на пике эмоций.",
            "Ты уже дал мне достаточно, чтобы не просить пересказывать всё сначала. Сейчас важнее выбрать один посильный шаг и не усугубить положение поспешным решением.",
        ))
    elif context_text and decision.get("intent") == "emotional_support":
        return choose((
            "Я помню, что ты уже рассказал. Не буду заставлять тебя проходить через это заново. Давай сейчас не тащить всё сразу — я рядом.",
            "Не забыл твоих слов. Повторять их не нужно. Побудем с тем, что происходит сейчас, шаг за шагом.",
        ))
    core_answer = core_respond(
        query, context=context_text, has_image=has_image,
        life_state=life_state, variant_seed=str(seed or ""),
    )
    if core_answer is not None:
        return core_answer
    if has_image:
        return "Картинку получил, но сейчас не могу её рассмотреть. Не стану делать вид, будто что-то на ней разглядел. Расскажешь, что там?"
    reflective_answer = _reflective_fallback(query, choose)
    if reflective_answer is not None:
        return reflective_answer
    if re.search(r"\b(?:что происходит|что творится|как там дела)\b", lowered) and "город" in lowered:
        if life_state:
            location = str(life_state.get("location") or "").strip()
            activity = str(life_state.get("adventure") or "").strip()
            if location or activity:
                details = [f"Я сейчас в {location}." if location else "", activity]
                return " ".join(part for part in details if part)
        return "О всём городе сейчас достоверно не расскажу: у меня нет свежих сведений. Не хочу выдавать догадки за новости."
    if "кагалот" in lowered and re.search(r"\b(?:что нов|новост|слух|происходит|расскажи|как там|что там)\w*", lowered):
        if life_state:
            location = str(life_state.get("location") or "").strip()
            activity = str(life_state.get("adventure") or "").strip()
            weather = str(life_state.get("weather") or "").strip()
            details = [f"Я сейчас в {location}." if location else "", activity,
                       f"Погода у нас {weather.lower()}." if weather else ""]
            details = [part for part in details if part]
            if details:
                return "В Кагалоте пока вот что: " + " ".join(details)
        return "Пока свежих вестей у меня нет. Не стану выдавать старый слух за сегодняшнюю новость — амулет и так любит приукрашивать дорогу."
    if re.search(r"\bскандик\w*\b", lowered):
        return "Про Скандика давно не доходило надёжных вестей. Не стану придумывать, будто видел его вчера. Если узнаю что-нибудь — расскажу."
    if re.search(r"\b(?:глажу|гладить|чешу|чешет|ласкаю|играю)\b.*\bкошк", lowered) or (
        "кошк" in lowered and re.search(r"\b(?:глажу|чешу|ласкаю|играю)\b", lowered)
    ):
        cat_name = "Заплатке" if "заплат" in lowered else "твоей кошке"
        return f"{cat_name} повезло — ей досталась порция внимания. Передай от меня привет."
    if "после работы" in lowered or re.search(r"\bприш[её]л\b.*\bработ", lowered):
        return "Надеюсь, рабочий день не вымотал тебя окончательно. Хорошо, что он уже позади."
    if not mentioned and not query:
        return ""
    slow_reply = (
        "долго" in lowered and any(
            marker in lowered for marker in (
                "отвечаешь", "отвечал", "отвечала", "молчишь",
                "пропадал", "пропадала", "ждал", "ждала"
            )
        )
        or "задержка" in lowered and ("ответ" in lowered or "связ" in lowered)
    )
    if slow_reply:
        return choose((
            "Прости, связь между мирами сегодня запаздывает. Похоже, амулет опять решил, что время — вещь необязательная.",
            "Не сердись. Между нашими мирами иногда такая задержка, будто письмо несут через три заставы и одну грозу.",
            "Я здесь. Просто связь через амулет сегодня идёт с перебоями — у вас уже успевают смениться дни, пока моя реплика добирается.",
            "Похоже, амулет застрял где-то между мирами. Я уже начал подозревать, что он делает это нарочно.",
        ))
    if _is_wellbeing_prompt(lowered):
        return "Да жив-здоров. Подробности дня сейчас не под рукой — не хочу выдумывать. А ты как?"
    if re.search(r"\b(чем занимаешься|что делаешь|что поделываешь|как проводишь время)\b", lowered):
        return "Не стану сочинять занятие: сейчас не могу свериться с тем, чем занят в Кагалоте."
    if re.search(r"\b(привет|здравствуй|доброе утро|добрый вечер|хай|ку)\b", lowered):
        return choose((
            "Привет! Рад, что заглянул. Как ты?",
            "Здравствуй. Как день проходит?",
            "О, привет. Я тут, никуда не делся.",
            "Здравствуй! Рад тебя слышать.",
        ))
    if re.search(r"\b(спасибо|благодарю|спс)\b", lowered):
        return choose((
            "Да пустяки. Обращайся.",
            "Не за что. Рад, если пригодилось.",
            "Всегда пожалуйста. Только не привыкай, а то зазнаюсь.",
            "Пустяки. Главное, что дело сдвинулось.",
        ))
    if re.search(r"\b(кто ты|ты кто|расскажи о себе|что ты такое)\b", lowered):
        return choose((
            "Я Сказ. Чёрный кот, шесть лап, два хвоста. Живу в Кагалоте. А остальное лучше узнавать не за один вечер.",
            "Сказ. Живу в Кагалоте, перебиваюсь своими делами и иногда лезу туда, куда не стоило бы. Имя, думаю, ты уже запомнил.",
        ))
    if re.fullmatch(r"(?:интересно|ясно|понятно|ага|угу|хорошо|ладно|неплохо)[.!? ]*", lowered):
        return choose((
            "Да, тут есть о чём подумать.",
            "Угу. Не буду торопить тебя — я слушаю.",
            "Вот и я об этом задумался.",
        ))
    matches = search_messages_fn(chat_id, query, limit=5) if search_messages_fn and is_enabled_fn and is_enabled_fn(chat_id) and len(query) >= 3 else []
    if seed is not None:
        matches = [item for item in matches if item.get("telegram_message_id") != seed]
    if matches:
        best = matches[0]
        date = best.get("created_at") or "дата неизвестна"
        return (f"Погоди, это напоминает мне одну вашу старую запись. {best['display_name']} писал(а) "
                f"({date}): «{best['message'][:220]}». Похоже на то, о чём ты спрашиваешь?")
    if len(query.split()) <= 4 and not re.search(r"\b(?:почему|зачем|как|что|где|когда|можешь|поможешь|думаешь)\b", lowered):
        topic = " ".join(query.split()[:8]).strip(" ,.!?—-")[:100]
        if context_text and recent_skaz:
            previous = re.split(r"(?<=[.!?])\s+", recent_skaz[-1])[0][:100]
            return choose((
                f"Я помню, что мы говорили о «{previous}». А сейчас ты бросил: «{topic}». Это продолжение или новая мысль?",
                f"Нить разговора держу — «{previous}». Хочу понять, как к ней относится твоя фраза «{topic}».",
            ))
        return choose((
            f"Я услышал «{topic}», но не хочу додумывать за тебя. Что именно ты хотел этим сказать?",
            f"Так, «{topic}». Я уловил слова, но не уверен в их смысле — поясни мне одну деталь.",
        ))
    if re.search(r"\b(почему|зачем|как|что|где|когда|можешь|поможешь|думаешь)\b", lowered):
        topic = " ".join(query.split()[:8]).strip(" ,.!?—-")[:110]
        if context_text and recent_skaz:
            previous = re.split(r"(?<=[.!?])\s+", recent_skaz[-1])[0][:120]
            return choose((
                f"Я помню, что мы говорили о «{previous}». Теперь ты спрашиваешь: «{topic}». Давай разберём именно это.",
                f"Нить разговора держу: «{previous}». Я пока не уверен, что верно понял вопрос «{topic}» — уточни одну деталь.",
            ))
        return choose((
            f"Я пока не уверен, что правильно уловил вопрос про «{topic}». Не хочу гадать — уточни, что именно тебя интересует.",
            f"Я не уверен, что правильно понял вопрос о «{topic}». Не хочу гадать наугад — раскрой одну деталь, и я разберу её.",
        ))
    if query and len(query) > 2:
        topic = " ".join(query.split()[:8]).strip(" ,.!?—-")[:110]
        if context_text and recent_skaz:
            previous = re.split(r"(?<=[.!?])\s+", recent_skaz[-1])[0][:120]
            return (
                f"Я помню, что мы остановились на «{previous}», но не хочу насильно связывать это "
                f"с твоими словами про «{topic}». Ты продолжаешь прежнюю мысль или уже о другом?"
            )
        return (
            f"Я не хочу отвечать наугад. Правильно ли я понял, что ты говоришь о «{topic}»? "
            "Уточни, какую сторону этой мысли мне разобрать."
        )
    return choose((
        "Я здесь. Рассказывай, что стряслось.",
        "Слушаю. Сегодня я никуда не тороплюсь.",
        "Ну, я на месте. Что у тебя?",
    ))


