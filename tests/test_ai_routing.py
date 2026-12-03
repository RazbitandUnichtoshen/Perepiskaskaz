import sys
from pathlib import Path
import base64

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bot import build_openrouter_content


def test_openrouter_content_stays_text_only_without_images():
    assert build_openrouter_content("hello") == "hello"


def test_openrouter_content_encodes_images_as_data_urls():
    payload = build_openrouter_content("describe this", [b"fake-jpeg"])
    assert payload[0] == {"type": "text", "text": "describe this"}
    assert payload[1]["type"] == "image_url"
    assert payload[1]["image_url"]["url"] == (
        "data:image/jpeg;base64," + base64.b64encode(b"fake-jpeg").decode("ascii")
    )


def test_openrouter_content_supports_multiple_images():
    payload = build_openrouter_content("compare", [b"one", b"two"])
    assert len(payload) == 3
    assert payload[1]["image_url"]["url"].endswith(base64.b64encode(b"one").decode("ascii"))
    assert payload[2]["image_url"]["url"].endswith(base64.b64encode(b"two").decode("ascii"))



def test_ordinary_fallback_without_ai(monkeypatch):
    import bot
    monkeypatch.setattr(bot, "is_enabled", lambda chat_id: False)
    answer = bot.ordinary_fallback(-100, "Привет")
    assert "обычном режиме без ИИ" in answer
    assert "/lore" in answer


def test_ordinary_fallback_can_search_saved_text(monkeypatch):
    import bot
    monkeypatch.setattr(bot, "is_enabled", lambda chat_id: True)
    monkeypatch.setattr(bot, "search_messages", lambda chat_id, query, limit: [
        {"display_name": "Путник", "created_at": "вчера", "message": "Нашли старую запись"}
    ])
    answer = bot.ordinary_fallback(-100, "@chronicle где артефакт")
    assert "Нашёл похожие записи" in answer
    assert "Нашли старую запись" in answer


def test_ordinary_fallback_is_honest_about_images():
    import bot
    answer = bot.ordinary_fallback(-100, "[photo]", has_image=True)
    assert "не могу" in answer
    assert "распознать" in answer



def test_memory_merge_preserves_old_facts_and_combines_evidence():
    from bot import merge_group_memory
    previous = {
        "events": [{"text": "Открыли старую таверну", "participants": ["Аня"],
                    "status": "confirmed", "evidence_ids": ["10"]}]
    }
    incoming = {
        "events": [{"text": "Открыли старую таверну", "participants": ["Борис"],
                    "status": "tentative", "evidence_ids": ["11"]},
                   {"text": "Нашли спрятанный ключ", "participants": ["Китан"],
                    "status": "confirmed", "evidence_ids": ["12"]}]
    }
    merged = merge_group_memory(previous, incoming)
    assert len(merged["events"]) == 2
    tavern = merged["events"][0]
    assert tavern["evidence_ids"] == ["10", "11"]
    assert tavern["participants"] == ["Аня", "Борис"]
    assert tavern["status"] == "confirmed"


def test_memory_merge_caps_oldest_items_without_erasing_recent():
    from bot import merge_group_memory
    previous = {"events": [
        {"text": f"Событие {i}", "participants": [], "status": "confirmed", "evidence_ids": []}
        for i in range(65)
    ]}
    merged = merge_group_memory(previous, {"events": []}, per_category_limit=60)
    assert len(merged["events"]) == 60
    assert merged["events"][0]["text"] == "Событие 5"
    assert merged["events"][-1]["text"] == "Событие 64"
