"""A deterministic, persistent notebook for Skaz's interworld research.

This is a fictional personal-life layer, deliberately separate from book canon.
It uses only the Python standard library and the existing SQLite world-state store.
"""
from storage import (get_skaz_world_state, save_skaz_world_state,
                     get_due_skaz_artifact_actions, mark_skaz_artifact_action_applied)

STATE_KEY = "interworld-notebook-v1"

# Each discovery is a small, grounded step. Reliability describes the source,
# not whether a magical crossing has been proven.
DISCOVERIES = (
    {
        "day": 0, "kind": "first_note", "title": "Первая страница",
        "source": "Личная тетрадь Сказа", "source_type": "собственное наблюдение",
        "reliability": "высокая для факта записи; ничего не доказывает о переходах",
        "finding": "Сказ записал главный вопрос: амулет уже переносит голос и изображение через непонятную границу, но неизвестно, почему связь пропускает это, а не самого наблюдателя.",
        "status": "открытый вопрос", "next": "Отделить свойства самого амулета от свойств места, где он работает."
    },
    {
        "day": 2, "kind": "rumour", "title": "Слух о дверях без стен",
        "source": "Разговор с пожилым переплётчиком у Соляного ряда",
        "source_type": "пересказ чужих слов", "reliability": "низкая",
        "finding": "Переплётчик вспомнил дорожную байку о дверях, которые появлялись в пустом месте на рассвете. Он не видел их сам и не помнит имени рассказчика.",
        "status": "не подтверждено", "next": "Найти первоисточник байки или хотя бы независимый рассказ."
    },
    {
        "day": 5, "kind": "catalogue", "title": "Запись в описи Летта",
        "source": "Потрёпанная опись мастерской переплётчика Летта",
        "source_type": "прочитанная запись", "reliability": "средняя: запись подлинная, но пересказывает чужой трактат",
        "finding": "В описи упомянута рукопись «О местах тонкой границы». Рядом приписано, что её передали странствующему лекарю; самой рукописи в мастерской нет.",
        "status": "подтверждено существование упоминания, не самой рукописи", "next": "Выяснить, кто был лекарем и куда он направился."
    },
    {
        "day": 9, "kind": "dead_end", "title": "Ложный след в дорожном указателе",
        "source": "Старая дорожная карта с пустым квадратом на полях",
        "source_type": "осмотр предмета", "reliability": "низкая",
        "finding": "Пустой квадрат оказался местом, где выцвела печать владельца карты. Никакой скрытой дороги под ним нет. Сказу пришлось вычеркнуть красивую, но поспешную догадку.",
        "status": "гипотеза опровергнута", "next": "Не считать странные отметки на картах доказательством без проверки."
    },
    {
        "day": 14, "kind": "manuscript", "title": "Зеркало чужого неба",
        "source": "Фрагмент безымянной рукописи из лавки старых бумаг",
        "source_type": "прочитанный фрагмент", "reliability": "низкая или средняя: неизвестны автор и дата",
        "finding": "В притче описано зеркало, которое отражало не комнату, а небо над незнакомым городом. Текст написан как сказание, поэтому Сказ не считает зеркало реальным устройством.",
        "status": "прочитана притча; фактическая основа неизвестна", "next": "Проверить, встречается ли похожий образ в независимых источниках."
    },
    {
        "day": 20, "kind": "observation", "title": "Окно не равно проходу",
        "source": "Собственные наблюдения за амулетом",
        "source_type": "повторное наблюдение", "reliability": "средняя: наблюдения личные, условий пока мало",
        "finding": "Связь передаёт изображение и речь, но это не доказывает, что граница пропускает материальные предметы. Сказ впервые записал это как отдельное различие, а не как досадную помеху.",
        "status": "рабочее наблюдение", "next": "Проверить, меняется ли качество связи при смене места и погоды."
    },
    {
        "day": 28, "kind": "contradiction", "title": "Два рассказа — две стороны",
        "source": "Записи двух возчиков, хранившиеся у трактирщика",
        "source_type": "сопоставление свидетельств", "reliability": "средняя: оба пересказывают услышанное",
        "finding": "Один рассказ утверждает, что странник вернулся через зеркало, другой — что зеркало было разбито до его исчезновения. Возможно, речь о разных событиях; возможно, кто-то перепутал детали.",
        "status": "источники противоречат друг другу", "next": "Не склеивать рассказы в одну историю; искать даты и имена."
    },
    {
        "day": 38, "kind": "craft", "title": "Заметка о серебряной амальгаме",
        "source": "Поля трактата о зеркальном ремесле",
        "source_type": "прочитанная техническая заметка", "reliability": "средняя для ремесленного описания, низкая для магических выводов",
        "finding": "Автор объясняет, как старые мастера добивались ровного отражающего слоя. На полях другой рукой добавлено: «не всякое отражение возвращает увиденное». Сказ пока не знает, имеет ли приписка отношение к его поискам.",
        "status": "материальный факт отделён от толкования", "next": "Узнать, кто оставил пометку на полях."
    },
    {
        "day": 52, "kind": "dead_end", "title": "Неподходящий свидетель",
        "source": "Рассказ торговца стеклом",
        "source_type": "устное свидетельство", "reliability": "низкая",
        "finding": "Торговец уверял, что видел человека, вышедшего из зеркала, но позже выяснилось, что он пересказывал театральный трюк. Сказ записал не только историю, но и причину, по которой ей нельзя доверять.",
        "status": "источник дискредитирован", "next": "Спросить о месте представления: иногда даже выдумка оставляет проверяемые следы."
    },
    {
        "day": 68, "kind": "pattern", "title": "Повторяющийся знак",
        "source": "Сопоставление трёх независимых описаний",
        "source_type": "сравнение записей", "reliability": "средняя",
        "finding": "В трёх текстах, не связанных одним переписчиком, повторяется образ разомкнутого круга рядом с описанием чужого голоса. Это может быть общим символом, орнаментом или поздней ошибкой копирования.",
        "status": "совпадение найдено, значение не установлено", "next": "Проверить происхождение знака и не приписывать ему значение заранее."
    },
    {
        "day": 88, "kind": "test", "title": "Опыт с расстоянием",
        "source": "Дневник наблюдений за амулетом",
        "source_type": "личный опыт", "reliability": "средняя: условия не полностью контролировались",
        "finding": "Сказ сравнил отклик амулета в двух знакомых местах. Разница оказалась меньше, чем он ожидал; прежняя мысль, будто расстояние само по себе ослабляет связь, пока не подтверждается.",
        "status": "одна гипотеза ослаблена", "next": "Повторить наблюдение при одинаковой погоде и в одно время суток."
    },
    {
        "day": 112, "kind": "archive", "title": "Указатель на монастырский архив",
        "source": "Письмо бывшего архивного служителя",
        "source_type": "письменное свидетельство", "reliability": "средняя: автор назван, оригинал письма сохранён",
        "finding": "В письме упоминается короб с записями о «голосах из закрытых комнат». Неясно, речь о суеверии, акустике или чём-то ином. Короб, возможно, до сих пор хранится в архиве.",
        "status": "проверяемая зацепка", "next": "Найти архив и выяснить, сохранился ли короб."
    },
    {
        "day": 140, "kind": "reflection", "title": "Не всякая дверь должна открываться",
        "source": "Личная запись Сказа после пересмотра тетради",
        "source_type": "вывод из накопленных заметок", "reliability": "высокая как описание его позиции",
        "finding": "Сказ записал, что не станет испытывать амулет способом, который может оборвать связь или навредить кому-либо. Желание увидеть другой мир не отменяет осторожности.",
        "status": "личное решение", "next": "Искать безопасные способы наблюдения, а не пытаться силой открыть проход."
    },
    {
        "day": 175, "kind": "open_question", "title": "Голос по ту сторону",
        "source": "Сводка всех прежних записей",
        "source_type": "аналитическая заметка", "reliability": "высокая для перечня известных фактов, низкая для гипотез",
        "finding": "Пока известно только то, что связь существует и передаёт некоторые сигналы. Ни один найденный текст не доказывает возможность физического перехода. Сказ впервые сформулировал вопрос иначе: не «где дверь?», а «что именно делает границу проницаемой для голоса?».",
        "status": "исследование продолжается", "next": "Сравнить условия передачи голоса и изображения, не подвергая амулет риску."
    }
)

# Objects from the user's world may appear in Skaz's world, but their arrival
# is never treated as proof of a portal. These are persistent discoveries in
# the bot-only storyline, separate from the five-book canon.
INTERWORLD_ARTIFACTS = (
    {
        "day": 3, "id": "black_glass_slab", "name": "Чёрная стеклянная дощечка",
        "object": "плоская чёрная пластина неизвестного назначения",
        "found_at": "Сухой Поворот",
        "appearance": "плоская чёрная дощечка со стеклянным лицом, гладкими боками и крошечным круглым отверстием; на ней нет ни рукояти, ни застёжки",
        "condition": "не включается; корпус цел, но на углу есть скол, а внутри ничего не гремит",
        "clue": "на стекле на мгновение проступил слабый прямоугольный отблеск, хотя вокруг не было ни окна, ни пламени; повторить это пока не удалось",
        "question": "Сказ не знает, стоит ли вскрывать находку, искать мастера по стеклу или сперва попробовать понять, как она устроена снаружи",
        "status": "исследуется; назначение не установлено",
    },
    {
        "day": 11, "id": "single_earpiece", "name": "Пуговица с чужим шёпотом",
        "object": "маленький белый предмет-капля с решёткой",
        "found_at": "Почтовый дом Трёх Узлов",
        "appearance": "маленькая белая капля из твёрдого гладкого материала; внутри решётка, снаружи почти нет следов крепления",
        "condition": "иногда издаёт короткий треск и обрывок неразборчивого голоса, даже когда рядом никто не говорит",
        "clue": "голос звучит не как речь из соседней комнаты: он обрывается на одинаковом месте, будто повторяется один и тот же кусок",
        "question": "Сказ хочет выяснить, не связан ли наушник с чёрной дощечкой, но пока не решается хранить их рядом",
        "status": "исследуется; связь с первой находкой не доказана",
    },
    {
        "day": 24, "id": "plastic_card", "name": "Карта без герба",
        "object": "тонкая прямоугольная пластинка с цифрами и золотистым прямоугольником",
        "found_at": "старая почтовая дорога",
        "appearance": "тонкая прямоугольная пластинка; на ней ровные цифры, знак из четырёх дуг и золотистый прямоугольник",
        "condition": "не гнётся без усилия, не ржавеет и не похожа ни на одну известную Сказу монету или печать",
        "clue": "на обратной стороне есть короткая последовательность цифр; Сказ не понимает, является ли она номером, датой или просто меткой",
        "question": "Сказ спорит сам с собой: отнести ли её переплётчику, который умеет читать чужие знаки, или оставить рядом с остальными находками",
        "status": "назначение не установлено; личные данные не пытаться расшифровывать",
    },
    {
        "day": 43, "id": "instant_photo", "name": "Окно на бумаге",
        "object": "небольшая плотная карточка с цветным изображением",
        "found_at": "развалины Счётной башни",
        "appearance": "плотная белая карточка с цветным изображением незнакомой улицы, прямыми высокими домами и странными светящимися вывесками",
        "condition": "изображение выцвело по краям, но центральная часть различима; на обороте нет подписи",
        "clue": "на фотографии видна тень человека, которого невозможно опознать; Сказ не знает, снято ли это место в нашем мире или в каком-то третьем",
        "question": "Сказ хочет сравнить архитектуру с рисунками в дорожных книгах, прежде чем делать выводы",
        "status": "место на изображении неизвестно",
    },
    {
        "day": 72, "id": "metal_lighter", "name": "Карманный огонёк",
        "object": "небольшой металлический коробок с колёсиком и клапаном",
        "found_at": "у Соляных ворот",
        "appearance": "тяжёлый металлический предмет с колёсиком, крышкой и маленьким рычажком",
        "condition": "искрит, но огонь не появляется; внутри слышен слабый перекат, будто что-то осталось под оболочкой",
        "clue": "местный кузнец узнаёт принцип искры, но не понимает, зачем предмету такая плотная оболочка и странный клапан",
        "question": "Сказу предстоит решить, доверить ли вещь кузнецу или не позволять никому разбирать её без наблюдений",
        "status": "частично понятен принцип; устройство не установлено",
    },
)

def _load():
    state = get_skaz_world_state(STATE_KEY) or {}
    state.setdefault("entries", [])
    state.setdefault("last_discovery_day", -1)
    state.setdefault("artifacts", [])
    state.setdefault("found_artifact_ids", [])
    return state

def ensure_interworld_notebook(created_at="world-start"):
    state = _load()
    if not state["entries"]:
        first = DISCOVERIES[0]
        state["entries"].append({
            "index": 1, **first, "day_index": 0,
            "created_at": str(created_at)
        })
        state["last_discovery_day"] = 0
        save_skaz_world_state(state, created_at, STATE_KEY)
    return state

def advance_interworld_research(day_index, snapshot=None, adventure=None, created_at=""):
    """Add at most one scheduled notebook entry per in-world day, idempotently."""
    day = int(day_index)
    state = ensure_interworld_notebook(created_at or "world-start")
    known = {entry.get("kind") for entry in state["entries"]}
    added = None
    for discovery in DISCOVERIES[1:]:
        if day >= int(discovery["day"]) and discovery["kind"] not in known:
            added = discovery
            break
    if added is None:
        return None
    location = (snapshot or {}).get("location")
    entry = {
        "index": len(state["entries"]) + 1,
        **added,
        "day_index": day,
        "location": location or "место не записано",
        "day_note": ((adventure or {}).get("summary") or "")[:220],
        "created_at": str(created_at)
    }
    state["entries"].append(entry)
    state["last_discovery_day"] = day
    state["last_updated_at"] = str(created_at)
    save_skaz_world_state(state, created_at, STATE_KEY)
    return entry

def advance_interworld_artifact(day_index, snapshot=None, adventure=None, created_at=""):
    """Find one scheduled otherworld object once; preserve its mystery and history."""
    day = int(day_index)
    state = ensure_interworld_notebook(created_at or "world-start")
    found = set(state.get("found_artifact_ids", []))
    candidate = next(
        (item for item in INTERWORLD_ARTIFACTS
         if day >= int(item["day"]) and item["id"] not in found),
        None,
    )
    if candidate is None:
        return None
    record = {
        **candidate,
        "day_index": day,
        "actual_found_at": (snapshot or {}).get("location") or candidate["found_at"],
        "world_region": (snapshot or {}).get("region") or "не установлено",
        "found_during": ((adventure or {}).get("summary") or "")[:220],
        "created_at": str(created_at),
        "advice_status": "awaiting_conversation",
    }
    state.setdefault("artifacts", []).append(record)
    state.setdefault("found_artifact_ids", []).append(candidate["id"])
    state["last_artifact_day"] = day
    state["last_updated_at"] = str(created_at)
    save_skaz_world_state(state, created_at, STATE_KEY)
    return record


def classify_artifact_decision(artifact_id, decision_reply):
    """Extract a conservative action key from Skaz's explicit natural-language decision."""
    value = str(decision_reply or "").casefold()
    rejected = ("не последую", "не соглашусь", "не согласен", "не согласна",
                "совет не подходит", "отвергну совет", "откажусь от совета")
    modified = ("изменю совет", "по-своему", "немного иначе", "частично", "переделаю", "не совсем")
    accepted = ("принимаю совет", "согласен", "согласна", "послушаюсь", "ты прав", "ты права", "так и сделаю")
    if any(phrase in value for phrase in rejected):
        decision_type = "rejected"
        action_key = "leave_untouched"
    elif any(phrase in value for phrase in modified):
        decision_type = "modified"
        action_key = None
    elif any(phrase in value for phrase in accepted):
        decision_type = "accepted"
        action_key = None
    else:
        decision_type = "unclear"
        action_key = "leave_untouched"

    if action_key is None:
        if artifact_id == "black_glass_slab":
            if "мастер" in value or "рем" in value or "переплётчик" in value or "переплетчик" in value:
                action_key = "show_to_bookbinder"
            elif any(word in value for word in ("осмотр", "край", "скол")):
                action_key = "inspect_edges"
            elif any(word in value for word in ("вскры", "разбер")):
                action_key = "open_casing"
            else:
                action_key = "keep_unopened"
        elif artifact_id == "single_earpiece":
            if any(word in value for word in ("дощечк", "сравн", "рядом")):
                action_key = "compare_with_slab"
            elif "мастер" in value:
                action_key = "show_to_craftsman"
            else:
                action_key = "keep_apart"
        elif artifact_id == "plastic_card":
            if any(word in value for word in ("переплётчик", "переплетчик", "рем")):
                action_key = "show_to_bookbinder"
            elif any(word in value for word in ("цифр", "знак", "надпис")):
                action_key = "study_marks"
            else:
                action_key = "store_separately"
        elif artifact_id == "instant_photo":
            if "картограф" in value:
                action_key = "ask_cartographer"
            elif any(word in value for word in ("книг", "рисунк", "сравн", "архитект")):
                action_key = "compare_architecture"
            else:
                action_key = "preserve_photo"
        elif artifact_id == "metal_lighter":
            if any(word in value for word in ("кузнец", "мастер")):
                action_key = "show_to_smith"
            elif any(word in value for word in ("искр", "провер")):
                action_key = "test_spark"
            else:
                action_key = "keep_closed"
        else:
            action_key = "leave_untouched"
    return {"decision_type": decision_type, "action_key": action_key}


_ARTIFACT_ACTION_OUTCOMES = {
    ("black_glass_slab", "leave_untouched"): "Сказ решил пока не применять совет и оставил дощечку нетронутой; новых сведений не появилось.",
    ("black_glass_slab", "show_to_bookbinder"): "Рем осмотрел края и скол; он не стал вскрывать корпус, но заметил ровную светлую полоску под стеклом.",
    ("black_glass_slab", "inspect_edges"): "При осмотре скола обнаружилась тонкая светлая полоска под стеклом; корпус остался закрытым.",
    ("black_glass_slab", "open_casing"): "Попытка осторожно поддеть край оставила царапину; корпус не открылся, новых выводов нет.",
    ("black_glass_slab", "keep_unopened"): "Сказ убрал дощечку отдельно и решил не вскрывать её до появления более безопасного способа.",
    ("single_earpiece", "leave_untouched"): "Сказ решил не трогать предмет; повторяющийся обрывок голоса остался единственной зацепкой.",
    ("single_earpiece", "compare_with_slab"): "Когда предмет поднесли к дощечке, треск повторился, но голос не стал яснее; связь не доказана.",
    ("single_earpiece", "show_to_craftsman"): "Мастер осмотрел решётку, но не распознал устройство; предмет оставили целым.",
    ("single_earpiece", "keep_apart"): "Сказ хранит предмет отдельно от дощечки; новых звуков после переноса не было.",
    ("plastic_card", "leave_untouched"): "Сказ решил пока не трогать карту; её назначение осталось неизвестным.",
    ("plastic_card", "show_to_bookbinder"): "Рем прочитал цифры как последовательность, но не смог определить, что она обозначает.",
    ("plastic_card", "study_marks"): "Сказ переписал видимые цифры и знак в тетрадь; значение пока не установлено.",
    ("plastic_card", "store_separately"): "Карту убрали в отдельный конверт, не пытаясь использовать или расшифровывать её.",
    ("instant_photo", "leave_untouched"): "Сказ решил пока не вмешиваться и сохранил карточку в прежнем виде.",
    ("instant_photo", "compare_architecture"): "Рем сравнил линии на изображении с рисунками в дорожной книге; совпадения не нашлось.",
    ("instant_photo", "ask_cartographer"): "Картограф узнал тип городской планировки, но не смог назвать место.",
    ("instant_photo", "preserve_photo"): "Сказ убрал карточку между сухими листами, чтобы не повредить выцветшие края.",
    ("metal_lighter", "leave_untouched"): "Сказ решил не проверять предмет дальше и убрал его отдельно.",
    ("metal_lighter", "show_to_smith"): "Кузнец подтвердил, что колёсико даёт искру, но отказался вскрывать корпус без безопасного способа.",
    ("metal_lighter", "test_spark"): "Сказ проверил искру на открытом камне; огня не возникло, а клапан остался загадкой.",
    ("metal_lighter", "keep_closed"): "Сказ решил не вскрывать коробок и убрал его отдельно от других находок.",
}


def _artifact_action_outcome(artifact_id, action_key):
    return _ARTIFACT_ACTION_OUTCOMES.get(
        (str(artifact_id), str(action_key)),
        "Сказ записал, что пока не смог выполнить выбранный шаг; предмет остался без новых подтверждённых свойств.",
    )


def advance_interworld_artifact_actions(day_index, created_at=""):
    """Apply due advice consequences to shared artifact state exactly once."""
    day = int(day_index)
    pending = get_due_skaz_artifact_actions(day)
    if not pending:
        return []
    state = ensure_interworld_notebook(created_at or "world-start")
    applied = set(state.get("applied_consultation_ids", []))
    artifacts = state.setdefault("artifacts", [])
    log_by_id = {}
    changed = False
    events = []
    for consultation in pending:
        consultation_id = int(consultation["id"])
        artifact = next((item for item in artifacts if item.get("id") == consultation["artifact_id"]), None)
        if artifact is None:
            continue
        research_log = artifact.setdefault("research_log", [])
        prior = next((entry for entry in research_log if int(entry.get("consultation_id", -1)) == consultation_id), None)
        if prior is not None:
            outcome = prior["outcome"]
        else:
            outcome = _artifact_action_outcome(artifact["id"], consultation.get("action_key"))
            entry = {
                "consultation_id": consultation_id,
                "day_index": day,
                "decision_type": consultation.get("decision_type", "undetermined"),
                "action_key": consultation.get("action_key", "observe"),
                "outcome": outcome,
            }
            research_log.append(entry)
            artifact["research_status"] = outcome
            artifact["last_action_key"] = entry["action_key"]
            artifact["last_action_day"] = day
            applied.add(consultation_id)
            changed = True
        log_by_id[consultation_id] = outcome
        events.append({
            "consultation_id": consultation_id,
            "artifact_id": artifact["id"],
            "artifact_name": artifact["name"],
            "summary": f"{artifact['name']}: {outcome}",
        })
    if changed:
        state["applied_consultation_ids"] = sorted(applied)
        state["last_updated_at"] = str(created_at)
        save_skaz_world_state(state, created_at or "world-start", STATE_KEY)
    # Write the SQL checkpoint only after the world state. If interrupted between
    # these writes, the research_log lets the next tick finish without duplicating it.
    for consultation_id, outcome in log_by_id.items():
        mark_skaz_artifact_action_applied(consultation_id, outcome, day, created_at or "world-start")
    return events


def get_interworld_artifacts():
    return _load().get("artifacts", [])

def get_interworld_notebook():
    return _load().get("entries", [])

def format_interworld_context(limit=8):
    entries = get_interworld_notebook()
    if not entries:
        return "Тетрадь о границах миров ещё не заведена."
    lines = [
        "ЛИЧНАЯ ТЕТРАДЬ СКАЗА О ГРАНИЦАХ МИРОВ (отдельная ботовая история, не книжный канон):",
        "Мечта: однажды увидеть мир Деменции не через окно амулета, а собственными глазами. Способа перехода пока нет."
    ]
    for entry in entries[-max(1, int(limit)):]:
        lines.append(
            f"- Запись {entry['index']}: «{entry['title']}». Источник: {entry['source']} "
            f"({entry['source_type']}); надёжность: {entry['reliability']}. "
            f"Суть: {entry['finding']} Статус: {entry['status']} Следующий вопрос: {entry['next']}"
        )
    artifacts = get_interworld_artifacts()
    if artifacts:
        lines.append("ПРЕДМЕТЫ, ПРИШЕДШИЕ ИЗ НЕИЗВЕСТНОГО МИРА (их происхождение не доказано):")
        for item in artifacts[-5:]:
            lines.append(
                f"- {item['name']} ({item['object']}), найдено: {item['actual_found_at']}. "
                f"Вид: {item['appearance']}. Состояние: {item['condition']}. "
                f"Зацепка: {item['clue']} Статус: {item['status']} "
                f"Вопрос Сказа: {item['question']}"
            )
            if item.get("research_status"):
                lines.append(f"  Последний результат исследования: {item['research_status']}")
        lines.append(
            "Сказ не знает земных названий предметов: не называй находку смартфоном, наушником, банковской картой, фотографией или зажигалкой, пока собеседник сам не подскажет такое сравнение. Сначала описывай только видимые свойства. Сказ может сам заговорить об одной находке и попросить собеседника помочь решить, "
            "что делать дальше. Если просишь совета о конкретной находке, назови её точным именем из тетради и задай один ясный вопрос; не открывай второй вопрос, пока первый не получил ответа. Не перечисляй весь каталог без повода. Не утверждай, что вещи точно "
            "пришли из мира собеседника: это рабочая догадка. Не выдумывай новые свойства предметов."
        )
    lines.append(
        "Различай прочитанное, услышанное, проверенное и предположения. Не объявляй гипотезу фактом, "
        "не выдумывай новых записей и не утверждай, что найден физический проход. "
        "Упоминай эту мечту только когда она естественно подходит к разговору."
    )
    return "\n".join(lines)

def format_interworld_notebook_report():
    entries = get_interworld_notebook()
    if not entries:
        return "Пока тетрадь пуста. Надо бы начать с чистой страницы."
    lines = [
        "ТЕТРАДЬ СКАЗА: ПОИСК ПУТИ МЕЖДУ МИРАМИ",
        "Это личные заметки Сказа, не подтверждение книжного канона и не доказательство существования прохода."
    ]
    for entry in entries:
        lines.append(
            f"\n{entry['index']}. {entry['title']} — {entry['source']}\n"
            f"Надёжность: {entry['reliability']}\n"
            f"{entry['finding']}\nСтатус: {entry['status']}\nДальше: {entry['next']}"
        )
    artifacts = get_interworld_artifacts()
    if artifacts:
        lines.append("\nНАЙДЕННЫЕ ПРЕДМЕТЫ:")
        for item in artifacts:
            lines.append(
                f"\n- {item['name']} — {item['appearance']}\n"
                f"Состояние: {item['condition']}\nЗацепка: {item['clue']}\n"
                f"Вопрос: {item['question']}\nСтатус: {item['status']}"
            )
            for result in item.get("research_log", [])[-3:]:
                lines.append(f"  Результат: {result.get('outcome', '')}")
    lines.append(
        "\nПока Сказ умеет поддерживать связь через амулет, но не знает, можно ли пройти сквозь неё самому."
    )
    return "\n".join(lines)
