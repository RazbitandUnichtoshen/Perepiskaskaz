"""Long-term, private-to-the-world goals for Skaz's non-canonical acquaintances.

Progress is global and persistent, but hidden from Skaz until a plausible
encounter lets him learn about it. This is Telegram side-story material only.
"""
import hashlib
import json
from storage import connect, get_skaz_npc_relationships

GOALS = {
    "rem": ("Рем", "Собрать и переплести разрозненный городской реестр",
            ("найти подходящие листы и проверить их состояние",
             "разыскать недостающие записи у старых заказчиков",
             "сверить противоречивые даты и имена",
             "собрать листы в единый переплёт")),
    "tirsa": ("Тирса", "Вывести в продажу собственную смесь настоя",
              ("подобрать основу и пропорции трав",
               "найти надёжного поставщика сушёных ягод",
               "дать попробовать смесь нескольким постоянным покупателям",
               "решить, стоит ли оставлять её в продаже")),
    "vel": ("Вель", "Добиться ремонта ненадёжного складского фонаря",
            ("выяснить, почему фонарь гаснет на холоде",
             "достать подходящее стекло и фитиль",
             "проверить починку во время ночного обхода",
             "убедиться, что фонарь выдерживает несколько смен")),
    "lior": ("Лиор", "Подготовить телегу к дальнему рейсу по Серому тракту",
             ("найти замену изношенному ремню упряжи",
              "отложить деньги на колёсную втулку",
              "договориться о попутном грузе",
              "отправиться в путь, когда телега будет готова")),
    "ennek": ("Эннек", "Привести в порядок старую лодку и речные снасти",
              ("осмотреть днище и отметить слабые места",
               "заменить повреждённую верёвку и крепления",
               "проверить лодку на тихой воде",
               "вернуть снасти в рабочее состояние")),
}

def _roll(npc_id, day, label, size=100):
    raw = hashlib.sha256(f"npc-goal-v1:{npc_id}:{int(day)}:{label}".encode()).digest()
    return int.from_bytes(raw[:8], "big") % size

def _ensure_schema():
    with connect() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS skaz_npc_goals(
            npc_id TEXT PRIMARY KEY, npc_name TEXT NOT NULL, title TEXT NOT NULL,
            steps_json TEXT NOT NULL, progress INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'active', start_day INTEGER NOT NULL,
            last_progress_day INTEGER, known INTEGER NOT NULL DEFAULT 0,
            completed_day INTEGER
        );
        CREATE TABLE IF NOT EXISTS skaz_npc_goal_log(
            id INTEGER PRIMARY KEY AUTOINCREMENT, npc_id TEXT NOT NULL,
            day_index INTEGER NOT NULL, step_index INTEGER NOT NULL,
            description TEXT NOT NULL, discovered_day INTEGER,
            discovery_source TEXT NOT NULL DEFAULT '',
            UNIQUE(npc_id, day_index)
        );
        CREATE INDEX IF NOT EXISTS idx_skaz_npc_goal_log_known
            ON skaz_npc_goal_log(npc_id, discovered_day, day_index);
        """)

def advance_npc_goals(day_index, adventure=None, encounter=None, created_at=None):
    """Advance every acquaintance's independent goal once per day; reveal only in person."""
    _ensure_schema()
    day = int(day_index)
    quiet = (adventure or {}).get("kind") in ("quiet", "rest")
    relationships = {row["npc_id"]: row for row in get_skaz_npc_relationships()}
    encounter_rows = encounter if isinstance(encounter, (list, tuple)) else [encounter]
    encountered_ids = {
        str(item.get("npc_id"))
        for item in encounter_rows
        if isinstance(item, dict)
        and item.get("npc_id")
        and item.get("status") in (None, "met")
    }
    with connect() as db:
        for npc_id, (name, title, steps) in GOALS.items():
            relation = relationships.get(npc_id)
            if not relation:
                continue
            db.execute(
                """INSERT OR IGNORE INTO skaz_npc_goals
                   (npc_id,npc_name,title,steps_json,progress,start_day)
                   VALUES(?,?,?,?,0,?)""",
                (npc_id, name, title, __import__("json").dumps(steps, ensure_ascii=False),
                 int(relation["first_day"])),
            )
            row = db.execute("SELECT * FROM skaz_npc_goals WHERE npc_id=?", (npc_id,)).fetchone()
            if row["status"] == "active" and day > int(row["start_day"]) and row["last_progress_day"] != day:
                chance = 12 if quiet else 30
                if _roll(npc_id, day, "progress") < chance:
                    steps_data = __import__("json").loads(row["steps_json"])
                    next_progress = min(len(steps_data), int(row["progress"]) + 1)
                    description = steps_data[next_progress - 1]
                    db.execute(
                        """UPDATE skaz_npc_goals SET progress=?,last_progress_day=?,
                           status=?,completed_day=? WHERE npc_id=? AND last_progress_day IS NOT ?""",
                        (next_progress, day, "completed" if next_progress == len(steps_data) else "active",
                         day if next_progress == len(steps_data) else None, npc_id, day),
                    )
                    db.execute(
                        """INSERT OR IGNORE INTO skaz_npc_goal_log
                           (npc_id,day_index,step_index,description) VALUES(?,?,?,?)""",
                        (npc_id, day, next_progress, description),
                    )
            # A meeting is a plausible source. Reveal earlier accumulated changes
            # only when Skaz actually encounters this resident on this day.
            if npc_id in encountered_ids:
                db.execute(
                    "UPDATE skaz_npc_goals SET known=1 WHERE npc_id=?", (npc_id,)
                )
                db.execute(
                    """UPDATE skaz_npc_goal_log SET discovered_day=?,discovery_source=?
                       WHERE npc_id=? AND discovered_day IS NULL AND day_index<=?""",
                    (day, "личная встреча", npc_id, day),
                )

def get_known_npc_goals():
    """Return only progress that Skaz has plausibly learned about in person."""
    _ensure_schema()
    with connect() as db:
        rows = db.execute(
            """SELECT g.npc_id,g.npc_name,g.title,g.steps_json,g.status AS actual_status,
                      g.completed_day AS actual_completed_day,
                      (SELECT MAX(known_log.step_index)
                         FROM skaz_npc_goal_log known_log
                        WHERE known_log.npc_id=g.npc_id
                          AND known_log.discovered_day IS NOT NULL) AS known_progress,
                      l.day_index,l.description,l.discovered_day,l.discovery_source
               FROM skaz_npc_goals g LEFT JOIN skaz_npc_goal_log l
                 ON l.npc_id=g.npc_id AND l.discovered_day IS NOT NULL
               WHERE g.known=1 ORDER BY g.npc_name,l.day_index""").fetchall()
    result = []
    for row in rows:
        item = dict(row)
        total_steps = len(json.loads(item.pop("steps_json")))
        known_progress = int(item.pop("known_progress") or 0)
        knows_completion = (
            item["actual_status"] == "completed" and known_progress >= total_steps
        )
        item["progress"] = known_progress
        item["status"] = "completed" if knows_completion else "active"
        item["completed_day"] = (
            item.pop("actual_completed_day") if knows_completion else None
        )
        item.pop("actual_status")
        result.append(item)
    return result

def format_known_npc_goals(rows):
    if not rows:
        return ""
    lines = ["ЧТО Я УЗНАЛ О ДОЛГИХ ДЕЛАХ ЗНАКОМЫХ (только услышанное при встречах):"]
    seen = set()
    for row in rows:
        npc_id = row["npc_id"]
        if npc_id not in seen:
            status = "дело завершено" if row["status"] == "completed" else "дело ещё продолжается"
            lines.append(f"- {row['npc_name']}: «{row['title']}» — {status}.")
            seen.add(npc_id)
        if row.get("description"):
            lines.append(
                f"  В день {row['discovered_day']} при личной встрече я узнал: {row['description']}."
            )
    return "\n".join(lines)
