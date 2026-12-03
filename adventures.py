"""Persistent, varied personal life events for Telegram Skaz; not book canon."""
import hashlib
from datetime import datetime, timezone
from storage import get_skaz_adventure, save_skaz_adventure
QUIET_CHANCE=28
SCENES=(
 {"kind":"errand","summary":"Сказ вышел по небольшому делу и задержался, услышав спор, в который не собирался вмешиваться."},
 {"kind":"meeting","summary":"Сказ разговорился с местным жителем. Тот начал с жалобы на погоду, а закончил историей, которую сам не до конца понимал."},
 {"kind":"rumour","summary":"Сказ услышал обрывок любопытного слуха. Пока неизвестно, правда ли это."},
 {"kind":"discovery","summary":"Сказ заметил странную мелочь, которую остальные прохожие будто не замечали."},
 {"kind":"trouble","summary":"Небольшая неприятность задержала Сказа: чужая вещь и чужая ссора почему-то оказались у него под лапами."},
 {"kind":"rest","summary":"Сказ никуда особенно не спешил и наблюдал за прохожими. Иногда это полезнее расспросов."},
 {"kind":"help","summary":"Сказ помог кому-то с пустяком. Благодарность оказалась неожиданно длинной, а награда — подозрительно съедобной."},
 {"kind":"detour","summary":"Сказ свернул с привычного пути из любопытства и потратил время на место, которого раньше не замечал."},
 {"kind":"work","summary":"Сказ взялся за мелкую работу, но быстро выяснилось, что договорённость каждый понимал по-своему."},
 {"kind":"journey","summary":"Сказ провёл часть дня в дороге среди путников. Он услышал несколько обрывков разговоров, но не стал делать вид, будто знает всю историю каждого встречного."},
)
def _pick(day_index,label,size):
 raw=hashlib.sha256(f"skaz-life-v3:{day_index}:{label}".encode("utf-8")).digest()
 return int.from_bytes(raw[:8],"big")%size
def daily_adventure(day_index,now=None,snapshot=None):
 if now is not None and not isinstance(now,datetime) and snapshot is None:
  snapshot,now=now,None
 existing=get_skaz_adventure(day_index)
 if existing:return existing
 if _pick(day_index,"quiet-or-active",100)<QUIET_CHANCE:
  event={"kind":"quiet","summary":"День прошёл без особых происшествий. Сказ занимался своими делами и не обязан ежедневно приносить новую историю."}
 else:event=dict(SCENES[_pick(day_index,"scene",len(SCENES))])
 event.update({"day_index":int(day_index),"place":(snapshot or {}).get("location","место не установлено"),
  "world_region":(snapshot or {}).get("region","не установлено"),
  "day_note":"Личная линия Telegram-Сказа; не книжный канон.",
  "created_at":(now or datetime.now(timezone.utc)).isoformat()})
 return save_skaz_adventure(day_index,event,event["created_at"])
def format_adventure_context(event):
 return ("ЛИЧНАЯ ЛЕТОПИСЬ СКАЗА (отдельная ботовая линия):\n"
  f"Место: {event['place']}. Регион: {event.get('world_region','не указан')}.\n"
  f"Что произошло: {event['summary']}\n"
  "Запись неизменяема. Не добавляй выдуманные подробности как свершившиеся факты. "
  "Тихий день — нормальная часть жизни.")
