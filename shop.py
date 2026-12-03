"""Bot-only Kitan's shop interaction and persistent purchases."""
import hashlib,re
from datetime import datetime,timezone
from storage import buy_skaz_shop_item,get_skaz_shop_state,get_skaz_shop_visit,save_skaz_shop_visit
CATALOG={
 # Keep the distinctive phrase before the generic "лампу" alias below.
 "warm_memory_lamp":{"name":"лампа цвета тёплого воспоминания","price":9,
  "aliases":("лампу цвета тёплого воспоминания","лампа цвета тёплого воспоминания","тёплого воспоминания")},
 "simple_lamp":{"name":"простая лампа","price":5,"aliases":("лампу","лампа","ламп","простую лампу","простых ламп")},
 "oil":{"name":"маленькая бутыль масла","price":2,"aliases":("масло","бутыль масла")},
 "wick":{"name":"моток фитиля","price":1,"aliases":("фитиль","моток фитиля")},
 "glass":{"name":"запасное стекло для лампы","price":3,"aliases":("стекло","запасное стекло")},
}
def is_shop_intent(message):
 return bool(re.search(r"лавк|магазин|прилав|заплатк|куп(ить|лю|и)|прод(ать|ай)",(message or "").casefold()))
def _pick(day,label,size):
 d=hashlib.sha256(f"skaz-shop-v2:{day}:{label}".encode()).digest()
 return int.from_bytes(d[:8],"big")%size
def record_shop_visit(snapshot,now=None):
 day=int(snapshot["day_index"])
 old=get_skaz_shop_visit(day)
 if old:return old
 roll=_pick(day,"attendant",100)
 if roll<43:
  who="Китан";scene="Китан сегодня оказался в лавке. Он занят делом за прилавком, но замечает Сказа и освобождает минуту для разговора."
 elif roll<86:
  who="Заплатка";scene="Заплатка устроилась на прилавке. Она не служащая, а привратник: сама решает, кого впускать и когда вмешаться."
 else:
  who="никого";scene="Лавка сейчас закрыта. Внутри никого не видно; можно осмотреться снаружи или прийти в другой день."
 visit={"day_index":day,"attendant":who,"scene":scene,"place":"лавка «Лампы Китана»",
  "note":"Отдельная Telegram-линия, не книжный эпизод.",
  "created_at":(now or datetime.now(timezone.utc)).isoformat()}
 return save_skaz_shop_visit(day,visit,visit["created_at"])
def process_purchase(message,now=None):
 text=(message or "").casefold()
 if not re.search(r"куп(ить|лю|и)",text):return None
 selected=None
 for item_id,item in CATALOG.items():
  if any(alias in text for alias in item["aliases"]):selected=(item_id,item);break
 if not selected:return {"ok":False,"unknown":True,"catalog":[x["name"] for x in CATALOG.values()]}
 item_id,item=selected
 match=re.search(r"\b(\d{1,2})\s*(?:шт|штук|штуки)?\b",text)
 quantity=max(1,min(int(match.group(1)),10)) if match else 1
 return buy_skaz_shop_item(item_id,item["name"],quantity,item["price"],(now or datetime.now(timezone.utc)).isoformat())
def format_shop_context(purchase=None,visit=None):
 state=get_skaz_shop_state()
 inventory=", ".join(f"{k}: {v} шт." for k,v in state["inventory"].items()) or "пока пусто"
 catalog="; ".join(f"{x['name']} — {x['price']} монет" for x in CATALOG.values())
 lines=["ЛАВКА КИТАНА (отдельная ботовая линия, не книжный канон):",
  "Книжный образ лавки и ламп не переписывай; цены и покупки ниже — только игровые условности.",
  f"Кошелёк Сказа: {state['coins']} монет. Инвентарь: {inventory}.",
  f"Условный ассортимент: {catalog}.",
   "Особенность лампы цвета тёплого воспоминания: янтарное стекло не показывает само воспоминание, а наполняет комнату оттенком того, к чему хочется вернуться. Это ботный товар, не новый книжный факт."]
 if visit:
  lines.append(f"СОХРАНЁННАЯ СЦЕНА: {visit['scene']} Место: {visit['place']}.")
  lines.append("Повторные вопросы в этот день относятся к той же сцене. Не меняй задним числом присутствующих.")
  if visit["attendant"]=="Китан":
   lines.append("Китан сдержан и немногословен, умеет слушать. Не заставляй его произносить длинные монологи.")
  elif visit["attendant"]=="Заплатка":
   lines.append("Заплатка говорит только с теми, кого сама выбирает; не любит город и эхо, называет себя свидетельницей, а не кошкой. Не делай её покладистой продавщицей.")
  else:lines.append("Не вводи внезапно Китана или Заплатку в эту уже сохранённую сцену.")
 if purchase:
  if purchase.get("ok"):lines.append(f"Покупка совершена: {purchase['quantity']} × {purchase['item_name']}, всего {purchase['total']} монет. Остаток: {purchase['coins']}. Не списывай повторно.")
  elif purchase.get("unknown"):lines.append("Точный товар не распознан. Не совершай покупку; уточни выбор. Ассортимент: "+", ".join(purchase["catalog"]))
  else:lines.append(f"Покупка не состоялась: нужно {purchase['needed']} монет, есть {purchase['coins']}.")
 return "\n".join(lines)
