"""Bot-only Kitan's shop interaction and persistent purchases."""
import re
from datetime import datetime, timezone

from storage import buy_skaz_shop_item, get_skaz_shop_state

# Prices and stock are invented for this Telegram side-story, not book canon.
CATALOG = {
    "simple_lamp": {"name": "простая лампа", "price": 5, "aliases": ("лампу", "лампа", "простую лампу")},
    "oil": {"name": "маленькая бутыль масла", "price": 2, "aliases": ("масло", "бутыль масла")},
    "wick": {"name": "моток фитиля", "price": 1, "aliases": ("фитиль", "моток фитиля")},
    "glass": {"name": "запасное стекло для лампы", "price": 3, "aliases": ("стекло", "запасное стекло")},
}

def is_shop_intent(message):
    return bool(re.search(r"лавк|магазин|прилав|заплатк|куп(ить|лю|и)|прод(ать|ай)", (message or "").casefold()))


def process_purchase(message, now=None):
    """Purchase only when the user explicitly asks to buy a recognizable catalog item."""
    text = (message or "").casefold()
    if not re.search(r"куп(ить|лю|и)", text):
        return None
    selected = None
    for item_id, item in CATALOG.items():
        if any(alias in text for alias in item["aliases"]):
            selected = (item_id, item)
            break
    if not selected:
        return {"ok": False, "unknown": True, "catalog": [x["name"] for x in CATALOG.values()]}
    item_id, item = selected
    qty_match = re.search(r"\b(\d{1,2})\s*(?:шт|штук|штуки)?\b", text)
    quantity = max(1, min(int(qty_match.group(1)), 10)) if qty_match else 1
    return buy_skaz_shop_item(
        item_id, item["name"], quantity, item["price"],
        (now or datetime.now(timezone.utc)).isoformat(),
    )


def format_shop_context(purchase=None):
    state = get_skaz_shop_state()
    inventory = ", ".join(
        f"{key}: {value} шт." for key, value in state["inventory"].items()
    ) or "пока пусто"
    catalog = "; ".join(
        f"{item['name']} — {item['price']} монет" for item in CATALOG.values()
    )
    lines = [
        "ЛАВКА КИТАНА (отдельная ботовая линия, не добавление к книжному канону):",
        "Лавка существует в мире Кагалота. В ней продают лампы и принадлежности к ним.",
        "За прилавком в конкретной сцене может быть Китан или Заплатка. Заплатка — не обычная служащая; она может присматривать за лавкой, решать, кого впускать, и разговаривать с посетителем.",
        f"Кошелёк Сказа: {state['coins']} монет. Его покупки: {inventory}.",
        f"Небольшой условный ассортимент ботовой симуляции: {catalog}. Цены и начальные монеты придуманы только для игры с ботом.",
        "Не утверждай, что Китан обязательно сидит за прилавком: выбирай естественно между ним и Заплаткой, учитывая их характеры и доступный книжный контекст.",
    ]
    if purchase:
        if purchase.get("ok"):
            lines.append(f"Покупка совершена и сохранена: {purchase['quantity']} × {purchase['item_name']}, всего {purchase['total']} монет. Остаток: {purchase['coins']} монет. Не отменяй её и не списывай деньги повторно.")
        elif purchase.get("unknown"):
            lines.append("Пользователь хочет купить вещь, но точный товар не распознан. Не совершай покупку; уточни, что именно он выбрал. Ассортимент: " + ", ".join(purchase["catalog"]))
        else:
            lines.append(f"Покупка не состоялась: не хватает монет. Нужно {purchase['needed']}, есть {purchase['coins']}. Ничего не добавляй в инвентарь.")
    return "\n".join(lines)
