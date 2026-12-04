"""Persistent long-running goals for Telegram Skaz."""
import hashlib, json
from storage import (connect, create_skaz_life_choice, get_pending_skaz_life_choice, get_latest_skaz_life_choice, get_skaz_life_focus)
SEEDS=(
 {"slug":"amulet_study","title":"Разобраться в амулете Сквозника","description":"Наблюдать за украденным амулетом, сверять заметки и искать безопасные способы изучить его, не рискуя окном.","milestones":["Сказ завёл заметки об амулете и записал, когда камень теплеет и как меняется его отблеск.","Он повторил наблюдения в разную погоду. Закономерности пока неясны, но записи уже можно сравнивать.","Сказ проверил, меняется ли отклик амулета в разных местах. Результат неоднозначен; он записал и совпадения, и неудачи.","Он осмотрел старую застёжку, не пытаясь вскрыть сам камень. Теперь понятнее, как амулет носили.","Сказ собрал заметки в одну тетрадь и отделил наблюдения от догадок. Тайна не раскрыта, но он лучше понимает, чего пока не знает."]},
 {"slug":"road_notebook","title":"Собрать собственный дорожный атлас","description":"Отмечать дороги, привалы и полезные места, добавляя к карте проверенные наблюдения.","milestones":["Сказ начал дорожный блокнот и отметил места, в которых уже бывал сам.","Он сверил знакомый отрезок пути с рассказом возчика и пометил расхождения.","В блокноте появились заметки о привале и погоде на дороге.","Сказ добавил ориентиры и пометил участок, который стоит проверить при следующем путешествии.","Он связал знакомые дороги в единый маршрутный лист. Атлас ещё неполон, но им уже можно пользоваться."]},
 {"slug":"satchel_repair","title":"Привести в порядок дорожную сумку","description":"Починить сумку и разложить вещи так, чтобы нужное не приходилось искать на ощупь.","milestones":["Сказ разобрал сумку и выяснил, какие швы разошлись, а какие вещи пора переложить.","Он раздобыл подходящую нить и укрепил самый слабый шов.","Сказ перебрал содержимое и отделил полезные мелочи от хлама.","Он закончил починку, проверил застёжки и снова собрал сумку. Теперь она не норовит рассыпаться в дороге."]},
 { "slug":"interworld_research","title":"Найти путь за границу миров","description":"Собирать и проверять записи древних книг о переходах между мирами, исследовать отклик амулета и понять, можно ли однажды самому увидеть мир по ту сторону связи.","milestones":[ "Сказ завёл отдельную тетрадь для поисков. Первые страницы посвящены слухам о дверях без стен и старым историям о странниках, которые будто бы возвращались не тем путём.", "В одной старой описи он нашёл упоминание трактата о «тонких местах» — участках, где границы пространства якобы становятся непрочными. Сам трактат пока не найден; Сказ записал источник слуха и не стал считать его доказательством.", "Сказ раздобыл потрёпанную рукопись с рассказом о зеркале, которое показывало не отражение, а чужое небо. Он выписал описание и отметил, что это может быть всего лишь притчей.", "Он сопоставил несколько рассказов с тем, как амулет откликается на расстояние и погоду. Совпадения есть, но ни одно пока не объясняет, как открыть проход.", "Сказ нашёл противоречия между источниками и переписал заметки начисто: отдельно свидетельства, отдельно слухи, отдельно собственные догадки. Он понял, что до настоящего пути ещё далеко, но теперь знает, какие вопросы проверять дальше." ] },\n)
def _pick(day,label,size):
 d=hashlib.sha256(f"skaz-projects-v1:{int(day)}:{label}".encode()).digest()
 return int.from_bytes(d[:8],"big")%max(1,int(size))
def ensure_skaz_projects(day_index=0,created_at="world-start"):
 with connect() as c:
  for p in SEEDS:
   c.execute("INSERT OR IGNORE INTO skaz_projects (slug,title,description,status,progress,target,start_day,last_progress_day,completed_day,milestone_json,created_at,updated_at) VALUES(?,?,?,'active',0,?,?,NULL,NULL,?,?,?)",(p["slug"],p["title"],p["description"],len(p["milestones"]),int(day_index),json.dumps(p["milestones"],ensure_ascii=False),str(created_at),str(created_at)))
def get_skaz_projects(status=None,limit=20):
 with connect() as c:
  q="SELECT slug,title,description,status,progress,target,start_day,last_progress_day,completed_day,milestone_json,created_at,updated_at FROM skaz_projects";args=[]
  if status:q+=" WHERE status=?";args.append(str(status))
  q+=" ORDER BY CASE status WHEN 'active' THEN 0 ELSE 1 END,start_day,slug LIMIT ?";args.append(max(1,min(int(limit),50)));rows=c.execute(q,args).fetchall()
 out=[]
 for row in rows:
  item=dict(row)
  try:item["milestones"]=json.loads(item.pop("milestone_json"))
  except (TypeError,ValueError):item["milestones"]=[]
  out.append(item)
 return out
def get_skaz_project_log(slug=None,limit=12):
 with connect() as c:
  q="SELECT id,project_slug,day_index,event_type,description,created_at FROM skaz_project_log";args=[]
  if slug:q+=" WHERE project_slug=?";args.append(str(slug))
  q+=" ORDER BY day_index DESC,id DESC LIMIT ?";args.append(max(1,min(int(limit),50)))
  return [dict(x) for x in c.execute(q,args).fetchall()]

def maybe_create_skaz_life_choice(day_index, adventure, snapshot, created_at):
 """Offer an occasional real choice about which long-running goal gets priority."""
 day=int(day_index)
 pending=get_pending_skaz_life_choice()
 if pending:return pending
 latest=get_latest_skaz_life_choice()
 if day < 7 or (latest and day-int(latest["day_index"]) < 14):return None
 active=[p for p in get_skaz_projects("active",20) if int(p["start_day"])<=day]
 if len(active)<2:return None
 first_index=_pick(day,"life-choice-first",len(active))
 first=active[first_index]
 remaining=[p for p in active if p["slug"]!=first["slug"]]
 second=remaining[_pick(day,"life-choice-second",len(remaining))]
 prompt=(
  f"Я всё чаще думаю, чему отдавать свободное время. "
  f"Дело «{first['title']}» уже продвинулось до {first['progress']} этапа из {first['target']}, "
  f"но и «{second['title']}» не отпускает. На ближайшее время хочу выбрать, чему уделять больше сил. "
  "Как поступить?"
 )
 options=[
  {"key":"1","focus_project":first["slug"],"label":f"Сосредоточиться на деле «{first['title']}»","consequence":f"После совета собеседника Сказ решил уделять больше свободного времени делу «{first['title']}». Другие занятия не брошены, но это дело теперь в приоритете."},
  {"key":"2","focus_project":second["slug"],"label":f"Переключиться на «{second['title']}»","consequence":f"После совета собеседника Сказ решил уделять больше свободного времени делу «{second['title']}». Прежнее занятие не забыто, но временно отходит на второй план."},
 ]
 return create_skaz_life_choice(day,prompt,options,created_at)


def format_skaz_life_choice_report():
 pending=get_pending_skaz_life_choice()
 if not pending:return "Сейчас у меня нет решения, которое я хотел бы переложить на тебя."
 lines=[f"Я хочу спросить тебя об одном деле (выбор №{pending['id']}):",pending["prompt"]]
 for option in pending["options"]:
  lines.append(f"{option['key']}. {option['label']}")
 lines.append(f"Ответь командой /choose {pending['id']} 1 или /choose {pending['id']} 2.")
 return "\n".join(lines)


def advance_skaz_projects(day_index,adventure,snapshot,created_at):
 day=int(day_index);ensure_skaz_projects(day,created_at);active=[p for p in get_skaz_projects("active",20) if int(p["start_day"])<=day]
 if not active:return []
 kind=(adventure or {}).get("kind","errand");chance=12 if kind in ("quiet","rest") else 38
 if _pick(day,"progress-chance",100)>=chance:return []
 focus=get_skaz_life_focus();focused=[item for item in active if item["slug"]==focus];p=focused[0] if focused and _pick(day,"follow-chosen-focus",100)<75 else active[_pick(day,"project-choice",len(active))];step=int(p["progress"])+1;milestones=p["milestones"]
 if step>len(milestones):return []
 place=(snapshot or {}).get("location","место не установлено");note=f"{milestones[step-1]} Место: {place}.";done=step>=int(p["target"])
 with connect() as c:
  cur=c.execute("UPDATE skaz_projects SET progress=?,status=?,last_progress_day=?,completed_day=?,updated_at=? WHERE slug=? AND status='active' AND (last_progress_day IS NULL OR last_progress_day<?)",(step,"completed" if done else "active",day,day if done else None,str(created_at),p["slug"],day))
  if cur.rowcount!=1:return []
  c.execute("INSERT OR IGNORE INTO skaz_project_log(project_slug,day_index,event_type,description,created_at) VALUES(?,?,?,?,?)",(p["slug"],day,"completed" if done else "milestone",note,str(created_at)))
 return [{"project_slug":p["slug"],"title":p["title"],"day_index":day,"event_type":"completed" if done else "milestone","description":note,"progress":step,"target":int(p["target"])}]
def format_projects_context(projects=None,recent_log=None):
 projects=projects if projects is not None else get_skaz_projects();recent_log=recent_log if recent_log is not None else get_skaz_project_log(limit=5)
 lines=["ДОЛГОСРОЧНЫЕ ЛИЧНЫЕ ДЕЛА СКАЗА (отдельная ботовая линия, не книжный канон):"];active=[p for p in projects if p.get("status")=="active"];completed=[p for p in projects if p.get("status")=="completed"]
 if active:
  for p in active:lines.append(f"- {p['title']}: этап {p['progress']} из {p['target']}. Замысел: {p['description']}")
 else:lines.append("Сейчас нет активных долгих проектов; Сказ может выбрать новое занятие.")
 if completed:lines.append("Завершённые дела: "+"; ".join(p["title"] for p in completed[-5:])+".")
 if recent_log:
  lines.append("Последние записанные шаги:")
  for e in reversed(recent_log[:5]):lines.append(f"- День {e['day_index']+1}, {e['project_slug']}: {e['description']}")
 focus=get_skaz_life_focus()
 if focus:
  focused=next((p for p in projects if p["slug"]==focus),None)
  if focused and focused.get("status")=="active":
   lines.append(f"ТЕКУЩИЙ ПРИОРИТЕТ, ВЫБРАННЫЙ ВМЕСТЕ С СОБЕСЕДНИКОМ: {focused['title']}. В свободное время Сказ чаще продвигает именно это дело; не отменяй выбор самовольно.")
 pending=get_pending_skaz_life_choice()
 if pending:
  lines.append("ЛИЧНЫЙ ВЫБОР, КОТОРЫЙ СКАЗ ЕЩЁ НЕ СДЕЛАЛ:")
  lines.append(pending["prompt"])
  for option in pending["options"]:
   lines.append(f"  {option['key']}. {option['label']}")
  lines.append(f"Если разговор располагает, Сказ может спросить мнение и предложить ответить /choose {pending['id']} 1 или /choose {pending['id']} 2. Не решай за собеседника и не повторяй вопрос в каждом сообщении.")
 latest=get_latest_skaz_life_choice()
 if latest and latest.get("status")=="chosen":
  lines.append(f"ПОСЛЕДСТВИЕ ПРЕЖНЕГО ВЫБОРА: {latest['consequence']}")
 lines.append("Не объявляй проект завершённым без статуса completed и не выдумывай шаги, которых нет в журнале. Не превращай каждый разговор в отчёт: упоминай проекты только когда уместно.")
 return "\n".join(lines)
def format_projects_report():
 projects=get_skaz_projects()
 if not projects:return "Пока я не завёл ни одного большого дела."
 lines=["Что у меня сейчас на уме:"]
 for p in projects:
  if p["status"]=="completed":lines.append(f"✓ {p['title']} — закончено.")
  else:lines.append(f"• {p['title']} — этап {p['progress']} из {p['target']}. {p['description']}")
 recent=get_skaz_project_log(limit=4)
 if recent:
  lines.append("Последние подвижки:")
  for e in reversed(recent):lines.append(f"• {e['description']}")
 return "\n".join(lines)
