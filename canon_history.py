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
    "lado":("Ладо",("Ладо",)),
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
    "traktirshchik_ramка":("Трактирщик рамки",("Трактирщик рамки","трактирщик")),
    "pinta_hozka":("Хозяйка Пинты",("Хозяйка Пинты","хозяйка «Пинты»")),
    "troll_topi":("Тролль Топей",("Тролль Топей",)),
    "zaplatka":("Заплатка",("Заплатка",)),
}
EVENT_TYPES={"meeting":"встреча","conversation":"разговор","help":"помощь","conflict":"разногласие","promise":"обещание","debt":"долг или услуга","other":"личный эпизод"}
INTERACTION=re.compile(r"\b(?:встретил(?:ся|ись)?|поговорил(?:и)?|помог(?:ли)?|выручил(?:и)?|спас(?:ли)?|поссорил(?:ся|ись)?|поспорил(?:и)?|обещал(?:и)?|договорил(?:ся|ись)?|передал(?:и)?|вернул(?:и)?|попросил(?:и)?|рассказал(?:и)?|обсудил(?:и)?|провёл|провела|провели|позвал(?:и)?|пригласил(?:и)?|обменялся|обменялись|отдал(?:и)?|взял(?:и)?|сидели|шли)\b",re.I)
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
        if len(sentence)<18 or len(sentence)>900 or not FIRST_PERSON.search(sentence) or not INTERACTION.search(sentence): continue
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
