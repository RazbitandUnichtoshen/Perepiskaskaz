"""Canon-safe personal story memory for Telegram Skaz."""
import hashlib
import re
from storage import connect

CANONICAL_CHARACTERS = {
    "kitan":("Китан",("Китан",)),
    "anya_yana":("Аня-Яна",("Аня-Яна","Аня","Яна")),
    "skvoznik":("Сквозник",("Сквозник",)),
    "bren":("Брен",("Брен",)),
    "skandik":("Скандик",("Скандик",)),
    "marik":("Марик",("Марик",)),
    "lesnaya_ten":("Лесная Тень",("Лесная Тень",)),
    "mother_kitan":("мать Китана",("мать Китана",)),
    "mara":("Мара",("Мара",)),
    "ort":("Орт",("Орт",)),
    "hek":("Хек",("Хек",)),
    "ugolyok":("Уголёк",("Уголёк",)),
    "tolsty":("Толстый",("Толстый",)),
    "otets_sever":("Отец Север",("Отец Север",)),
    "verden":("Верден",("Верден",)),
    "lado":("Ладо",("Ладо",)),
    "mirna":("Мирна",("Мирна",)),
    "leta":("Лета",("Лета",)),
    "osvi":("Овси",("Овси",)),
    "smotritel_hora":("Смотритель хора",("Смотритель хора","Смотритель хора пустых одежд")),
    "adel":("Адель",("Адель",)),
    "dorn_kosoy":("Дорн Косой",("Дорн Косой",)),
    "zhdan":("Ждан",("Ждан",)),
    "dana":("Дана",("Дана",)),
    "til":("Тил",("Тил",)),
    "traktirshchik_ramka":("Трактирщик рамки",("Трактирщик рамки",)),
    "pinta_hozka":("Хозяйка Пинты",("Хозяйка Пинты","хозяйка «Пинты»")),
    "troll_topi":("Тролль Топей",("Тролль Топей",)),
    "zaplatka":("Заплатка",("Заплатка",)),
}
EVENT_TYPES={"meeting":"встреча","conversation":"разговор","help":"помощь","conflict":"разногласие","promise":"обещание","debt":"долг или услуга","other":"личный эпизод"}
INTERACTION=re.compile(r"\b(?:встретил(?:ся|ись)?|встречал(?:ся|ись)?|увидел(?:ся|ись)?|заметил(?:и)?|поговорил(?:и)?|заговорил(?:и)?|поздоровался|помог(?:ли)?|выручил(?:и)?|спас(?:ли)?|поссорил(?:ся|ись)?|поспорил(?:и)?|обещал(?:и)?|договорил(?:ся|ись)?|передал(?:и)?|вернул(?:и)?|попросил(?:и)?|рассказал(?:и)?|обсудил(?:и)?|провёл|провела|провели|позвал(?:и)?|пригласил(?:и)?|обменялся|обменялись|отдал(?:и)?|взял(?:и)?|сидели|шли)\b",re.I)
NEGATED_INTERACTION=re.compile(r"\b(?:не|никогда не|ни разу не|ещё не|пока не)\s+(?:встретил(?:ся|ись)?|встречал(?:ся|ись)?|увидел(?:ся|ись)?|заметил(?:и)?|поговорил(?:и)?|заговорил(?:и)?|помог(?:ли)?|выручил(?:и)?|спас(?:ли)?|поссорил(?:ся|ись)?|поспорил(?:и)?|обещал(?:и)?|договорил(?:ся|ись)?|передал(?:и)?|вернул(?:и)?|попросил(?:и)?|рассказал(?:и)?|обсудил(?:и)?|провёл|провела|провели|позвал(?:и)?|пригласил(?:и)?|обменялся|обменялись|отдал(?:и)?|взял(?:и)?)\b",re.I)
HYPOTHETICAL=re.compile(r"\b(?:если бы|представим|допустим|возможно,|может быть,|я бы|мог бы|могла бы|хотел бы|хотела бы|будто бы)\b",re.I)
FIRST_PERSON=re.compile(r"\b(?:я|мы|мне|меня|мной|мой|моя|моё|мои)\b",re.I)

def _has_name(sentence, aliases):
    value = sentence.casefold()
    # Russian names often appear in oblique cases in natural narration:
    # Китана, Брену, Скандику, Сквозником. Accept common endings without
    # matching arbitrary longer words.
    endings = r"(?:а|у|ом|е|ы|и|ой|ем|ю|ей|ою|ею)?"
    return any(
        re.search(
            r"(?<![а-яёa-z0-9])" + re.escape(alias.casefold()) + endings + r"(?![а-яёa-z0-9])",
            value,
        )
        for alias in aliases
    )

def _kind(sentence):
    s=sentence.casefold()
    if re.search(r"\b(обещал|обещание|пообещал)\b",s): return "promise"
    if re.search(r"\b(долг|должен|вернул|возместил)\b",s): return "debt"
    if re.search(r"\b(поссор|поспор|разруг|обидел)\w*",s): return "conflict"
    if re.search(r"\b(помог|выручил|спас|починил)\w*",s): return "help"
    if re.search(r"\b(поговорил|обсудил|рассказал|обменялся)\w*",s): return "conversation"
    if re.search(r"\b(встретил|пересеклись|позвал|пригласил)\w*",s): return "meeting"
    return "other"

def extract_canon_stories_from_reply(reply):
    """Only explicit first-person interactions in Skaz's own generated reply qualify."""
    if not isinstance(reply,str) or not reply.strip(): return []
    parts=[x.strip() for x in re.split(r"(?<=[.!?…])\s+|\n+",reply) if x.strip()]
    found=[]; seen=set()
    for sentence in parts:
        if (len(sentence)<18 or len(sentence)>900 or not FIRST_PERSON.search(sentence)
                or not INTERACTION.search(sentence) or NEGATED_INTERACTION.search(sentence)
                or HYPOTHETICAL.search(sentence)):
            continue
        for cid,(name,aliases) in CANONICAL_CHARACTERS.items():
            if cid in seen or not _has_name(sentence,aliases): continue
            kind=_kind(sentence)
            found.append({"character_id":cid,"character_name":name,"event_type":kind,"title":f"{name}: {EVENT_TYPES[kind]}","summary":sentence[:700]})
            seen.add(cid)
    return found

def record_skaz_canon_story(character_id,day_index,event_type,title,summary,created_at):
    """Insert one immutable event; never store chat IDs or participant data."""
    character=CANONICAL_CHARACTERS.get(str(character_id))
    if not character or event_type not in EVENT_TYPES: return None
    title=str(title or "").strip()[:140]; summary=str(summary or "").strip()[:700]
    if not title or not summary or int(day_index)<0: return None
    day=int(day_index)
    key=hashlib.sha256(f"{character_id}:{day}:{event_type}:{' '.join(summary.casefold().split())}".encode()).hexdigest()
    with connect() as db:
        db.execute("INSERT OR IGNORE INTO skaz_canon_stories(event_key,character_id,character_name,day_index,event_type,title,summary,created_at) VALUES(?,?,?,?,?,?,?,?)",(key,character_id,character[0],day,event_type,title,summary,str(created_at)))
        row=db.execute("SELECT event_key,character_id,character_name,day_index,event_type,title,summary,created_at FROM skaz_canon_stories WHERE event_key=?",(key,)).fetchone()
    return dict(row) if row else None

def record_canon_stories_from_reply(reply,day_index,created_at):
    result=[]
    for item in extract_canon_stories_from_reply(reply):
        row=record_skaz_canon_story(item["character_id"],day_index,item["event_type"],item["title"],item["summary"],created_at)
        if row: result.append(row)
    return result

CANON_SCENE_ANCHORS = {
    # Only explicit, source-backed home/work locations are eligible.
    "pinta_hozka": {
        "location": "таверна «Пинта»", "chance": 28, "cooldown": 12,
        "basis": "Карточка хозяйки: она ведёт таверну «Пинта» и живёт над ней.",
        "scene": "Хозяйка может быть занята обычной работой за стойкой. Допустима короткая бытовая сцена: обменяться парой слов, попросить еды или услышать её сухое замечание.",
        "limits": "Не придумывай ей имя, семью, прошлое или новые тайны. Не смешивай её с трактирщиком обрамления; их тождество не установлено.",
    },
    "zaplatka": {
        "location": "таверна «Пинта»", "chance": 14, "cooldown": 18,
        "basis": "Карточка Заплатки говорит, что она выбрала «Пинту» домом; материалы арки «Лампы Китана» подтверждают, что она ходит между лавкой и «Пинтой».",
        "scene": "Возможен короткий разговор или наблюдение за Заплаткой в её привычном месте. Не делай её обязательной спутницей Сказа.",
        "limits": "Она чёрно-рыжая говорящая кошка, свидетельница; не путай её с другими кошками и не присваивай ей события Китана. Не раскрывай неизвестное происхождение и не придумывай её тайные знания.",
    },
    "anya_yana": {
        "location": "Малая Скобяная", "chance": 10, "cooldown": 24,
        "basis": "Карточка Ани/Яны указывает, что Дом «Звонкое» и её дело находятся на Малой Скобяной в Кагалоте.",
        "scene": "Возможен короткий деловой или бытовой разговор у Дома «Звонкое»; не превращай встречу в обязательный сюжетный поворот.",
        "limits": "Аня и Яна — две стороны одного человека. Не решай заранее, какая сторона активна: это зависит от того, как произнесено её имя. Не придумывай романтическую историю, прошлую близость или тайные договорённости со Сказом.",
    },
    "bren": {
        "location": "Квартал Охотников", "chance": 12, "cooldown": 20,
        "basis": "Карточка Брена прямо указывает его жильё в Квартале Охотников, Кагалот.",
        "scene": "Возможен короткий разговор у двора гильдии или казармы, если это естественно для текущего дела Сказа.",
        "limits": "Брен — молчаливый, жёсткий охотник. Не приписывай Сказу наставничество Брена, его отношения с Китаном или события книжных глав.",
    },
}


def format_canon_scene_opportunity(snapshot, day_index=None):
    """Offer one rare, source-anchored possibility; it is not a recorded encounter."""
    if not isinstance(snapshot, dict):
        return ""
    location = snapshot.get("location")
    day = int(snapshot.get("day_index", 0) if day_index is None else day_index)
    candidates = []
    for character_id, anchor in CANON_SCENE_ANCHORS.items():
        if anchor["location"] != location:
            continue
        previous = get_skaz_canon_stories(day_index=day, limit=1, character_id=character_id)
        if previous and day - int(previous[0]["day_index"]) < anchor["cooldown"]:
            continue
        roll = int(hashlib.sha256(f"canon-scene:{day}:{character_id}".encode()).hexdigest()[:8], 16) % 100
        if roll < anchor["chance"]:
            candidates.append((roll, character_id, anchor, previous))
    if not candidates:
        return ""
    candidates.sort(key=lambda item: (item[0], item[1]))
    _, character_id, anchor, previous = candidates[0]
    name = CANONICAL_CHARACTERS[character_id][0]
    if previous:
        continuity = f"У Сказа уже есть личная история с {name}: {previous[0]['summary']}"
        instruction = "Если встреча естественно случится, развивай именно эту линию и её последствия; не повторяй первое знакомство."
    else:
        continuity = f"Личная встреча Сказа с {name} ещё не записана."
        instruction = "Если сцена органично подходит к текущему разговору, можно начать с короткого первого знакомства; не создавай большую сюжетную арку за один ответ."
    return (
        "ВОЗМОЖНЫЙ ПОВОД ДЛЯ ЛИЧНОЙ СЦЕНЫ (НЕ свершившийся факт):\n"
        f"Место: «{snapshot['location']}». Персонаж: {name}. Основание: {anchor['basis']}\n"
        f"{continuity}\nВозможная сцена: {anchor['scene']}\n"
        f"Ограничения канона: {anchor['limits']}\n{instruction} "
        "Это лишь редкая возможность, а не обязательное событие. Не говори, что встреча уже состоялась, если не описываешь конкретное действие Сказа в ответе. "
        "Не упоминай этот внутренний повод пользователю и не выдумывай присутствие персонажа, если текущая сцена не складывается естественно."
    )


def get_skaz_canon_stories(day_index=None,limit=30,character_id=None):
    query="SELECT event_key,character_id,character_name,day_index,event_type,title,summary,created_at FROM skaz_canon_stories"
    clauses=[]; params=[]
    if day_index is not None: clauses.append("day_index<=?"); params.append(int(day_index))
    if character_id: clauses.append("character_id=?"); params.append(str(character_id))
    if clauses: query+=" WHERE "+" AND ".join(clauses)
    query+=" ORDER BY day_index DESC,event_key LIMIT ?"; params.append(max(1,min(int(limit),100)))
    with connect() as db: return [dict(x) for x in db.execute(query,params).fetchall()]

def get_skaz_canon_relationships(day_index=None):
    grouped={}
    for row in get_skaz_canon_stories(day_index,100):
        item=grouped.setdefault(row["character_id"],{"character_id":row["character_id"],"character_name":row["character_name"],"events":0,"first_day":row["day_index"],"last_day":row["day_index"],"last_story":row["summary"]})
        item["events"]+=1; item["first_day"]=min(item["first_day"],row["day_index"])
        if row["day_index"]>=item["last_day"]: item["last_day"],item["last_story"]=row["day_index"],row["summary"]
    return sorted(grouped.values(),key=lambda x:(-x["last_day"],x["character_name"]))

def format_skaz_canon_history_context(day_index=None,limit=16):
    rows=get_skaz_canon_stories(day_index,limit)
    if not rows:
        return "ЛИЧНЫЕ ИСТОРИИ С КНИЖНЫМИ ПЕРСОНАЖАМИ: пока нет записанных личных эпизодов. Не изображай старое знакомство. Новая встреча допустима только как отдельный правдоподобный эпизод Telegram-линии, не меняющий канон."
    lines=["ЛИЧНЫЕ ИСТОРИИ С КНИЖНЫМИ ПЕРСОНАЖАМИ (отдельная линия Сказа, не книжный канон):"]
    for rel in get_skaz_canon_relationships(day_index)[:8]:
        lines.append(f"- {rel['character_name']}: личных эпизодов — {rel['events']}; первый — день {rel['first_day']+1}, последний — день {rel['last_day']+1}.")
    for row in rows:
        lines.append(f"  День {row['day_index']+1}, {row['character_name']} ({EVENT_TYPES.get(row['event_type'],'личный эпизод')}): {row['summary']}")
    lines.append("Это единственное подтверждение личного прошлого Сказа с героями. Не добавляй им неподтверждённую биографию, местонахождение или знания. Новая встреча не обязательна; не повторяй записанные сцены.")
    return "\n".join(lines)
