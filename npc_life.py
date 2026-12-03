"""Persistent acquaintances for Telegram Skaz; all entries are bot-only NPCs."""
import hashlib
from storage import (get_skaz_npc_relationships, get_skaz_npc_history, record_skaz_npc_encounter,\n                     create_skaz_npc_event, get_skaz_npc_events)

NPCS = {
 "rem":{"name":"Рем","role":"переплётчик у Нижнего края","home":"Нижний край","personality":"ворчливый, аккуратный, не любит мокрую бумагу","detail":"может починить переплёт и знает толк в старых бумагах"},
 "tirsa":{"name":"Тирса","role":"торговка горячим настоем у Соляного ряда","home":"Соляной ряд","personality":"разговорчивая, наблюдательная, любит приукрасить слух","detail":"обменивает новости на истории и редко рассказывает их совсем одинаково"},
 "vel":{"name":"Вель","role":"ночной сторож возле складов","home":"склады Нижнего края","personality":"молчаливый, внимательный, не любит лишних вопросов","detail":"замечает тех, кто ходит по городу после закрытия лавок"},
 "lior":{"name":"Лиор","role":"возчик с Серого тракта","home":"Серый тракт","personality":"неторопливый, практичный, охотно торгуется","detail":"меняет дорожные новости на горячую еду"},
 "sivra_innkeeper":{"name":"Сивра из Долгого Брода","role":"хозяйка постоялого двора","home":"Долгий Брод","personality":"гостеприимная, памятливая, помнит лица лучше имён","detail":"может подсказать, кто недавно проходил через посёлок"},
 "ennek":{"name":"Эннек","role":"лодочник из Тихой Заводи","home":"Тихая Заводь","personality":"задумчивый, суеверный, любит речные байки","detail":"утверждает, что река иногда приносит вещи раньше людей"},
}
SCENES=("перекинулись парой слов и обменялись местными новостями","вместе переждали непогоду под одним навесом","обсудили странную находку, но пока не решили, что она означает","помогли друг другу с небольшим делом","встретились мельком; разговор вышел коротким, но доброжелательным","разошлись после небольшого спора, не поссорившись всерьёз")

def _pick(seed,label,size):
    digest=hashlib.sha256(f"{seed}:{label}".encode("utf-8")).digest()
    return int.from_bytes(digest[:8],"big")%size

def daily_npc_life(snapshot,created_at=None):
    """Advance encounters and independent NPC initiatives once per simulated day."""
    day=int(snapshot["day_index"])
    created=created_at or f"world-day-{day}"
    encounter=None
    if _pick(day,"encounter-chance",100)<54:
        npc_id=sorted(NPCS)[_pick(day,"npc",len(NPCS))]
        npc=NPCS[npc_id]
        scene=SCENES[_pick(day,"scene",len(SCENES))]
        record_skaz_npc_encounter(day,npc_id,npc["name"],snapshot["location"],scene,created)
        history=get_skaz_npc_history(npc_id,1)
        encounter=history[-1] if history and history[-1]["day_index"]==day else None

    # An NPC can take the initiative only after meeting Skaz at least once.
    # Their messages are persistent world events, not automatic claims of friendship.
    relationships=get_skaz_npc_relationships()
    if relationships and _pick(day,"initiative-chance",100)<28:
        eligible=[item for item in relationships if item["last_day"]<day]
        if eligible:
            selected=eligible[_pick(day,"initiative-npc",len(eligible))]
            npc_id=selected["npc_id"]
            npc=NPCS.get(npc_id)
            if npc and _pick(day,"initiative-kind",3) in (0,1,2):
                kind=_pick(day,"initiative-kind",3)
                templates=(
                    ("message","Записка от "+npc["name"],"Оставил короткую записку: хотел узнать, не заглянет ли Сказ при случае. Ничего срочного."),
                    ("request","Просьба от "+npc["name"],"Передал через знакомого просьбу помочь с небольшим делом. Согласие Сказа пока не предполагается."),
                    ("rumor","Новость от "+npc["name"],"Передал слух, который сам ещё не успел проверить. Это именно слух, не установленный факт."),
                )
                event_type,title,body=templates[kind]
                create_skaz_npc_event(npc_id,npc["name"],day,event_type,title,body,created)
    return {"encounter":encounter,"relationships":get_skaz_npc_relationships(),
            "initiatives":get_skaz_npc_events("pending",5)}

def format_npc_context(life):
    lines=["ЗНАКОМСТВА И ОТНОШЕНИЯ СКАЗА (отдельная ботная линия, не книжный канон):"]
    for item in life.get("relationships",[])[:8]:
        lines.append(f"- {item['npc_name']}: знакомы {item['encounters']} раз(а); отношение: {item['bond']}; последняя встреча: {item.get('last_location') or 'место неизвестно'}.")
    if not life.get("relationships"): lines.append("У Сказа пока нет устойчивых знакомств.")
    encounter=life.get("encounter")
    if encounter:
        lines.append(f"СЕГОДНЯШНЯЯ ВСТРЕЧА: Сказ встретил {encounter['npc_name']} в месте «{encounter['location']}»: {encounter['scene']}.")
        lines.append("Это уже записанное событие его личной жизни. Не меняй участника, место или исход встречи; можешь естественно рассказать о ней.")
    else:
        lines.append("Сегодняшняя встреча не состоялась или не попала в хронику. Не выдумывай встречу только ради ответа.")
    initiatives=life.get("initiatives",[])
    if initiatives:
        lines.append("ИНИЦИАТИВА ЖИТЕЛЕЙ (события уже записаны, не выдумывай их исход):")
        for event in initiatives:
            lines.append(f"- День {event['day_index']}: {event['title']}. {event['body']} Тип: {event['event_type']}.")
        lines.append("Эти события могут быть упомянуты естественно. Просьба не означает, что Сказ согласился; слух не является фактом.")
    lines.append("Знакомства развиваются постепенно: одна встреча не делает людей близкими друзьями. У NPC есть собственные дела, характер и мнение о Сказе; они не обязаны всегда соглашаться с ним или быть рядом.")
    return "\n".join(lines)

def format_acquaintances():
    relationships=get_skaz_npc_relationships()
    if not relationships: return "Пока ни с кем не успел толком познакомиться. Город большой."
    lines=["С кем Сказ уже знаком:"]
    for item in relationships:
        lines.append(f"• {item['npc_name']} — {item['bond']}; встречались {item['encounters']} раз(а). Последний раз: {item.get('last_location') or 'место не записано'}.")
    return "\n".join(lines)
