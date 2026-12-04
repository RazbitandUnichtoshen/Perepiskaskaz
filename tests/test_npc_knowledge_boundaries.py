import npc_life


def test_routine_is_context_not_personal_observation(monkeypatch):
    monkeypatch.setattr(npc_life, "get_skaz_npc_deeds", lambda npc_id, limit: [])
    life = {
        "relationships": [{
            "npc_id": "rem",
            "npc_name": "Рем",
            "encounters": 1,
            "bond": "знакомый",
            "trust": 0,
            "last_location": "Соляной ряд",
        }],
        "daily_routines": [{
            "npc_id": "rem",
            "npc_name": "Рем",
            "activity": "чинит переплёт",
            "place": "переплётная",
        }],
        "initiatives": [],
        "promises": [],
        "debts": [],
        "meetings": [],
        "meeting_outcomes": [],
        "known_goals": [],
    }

    context = npc_life.format_npc_context(life)

    assert "Сказ не видел всё это лично" in context
    assert "Не приписывай Сказу знание деталей" in context
    assert "обычное место на сегодня — переплётная" in context
    assert "Сказ встретил Рема" not in context


def test_rumor_is_explicitly_not_a_confirmed_fact(monkeypatch):
    monkeypatch.setattr(npc_life, "get_skaz_npc_deeds", lambda npc_id, limit: [])
    life = {
        "relationships": [],
        "daily_routines": [],
        "initiatives": [{
            "id": 17,
            "day_index": 8,
            "title": "Слух от Тирсы",
            "body": "Тирса пересказала услышанное у рынка; сама не знает, правда ли это.",
            "event_type": "rumor",
        }],
        "promises": [],
        "debts": [],
        "meetings": [],
        "meeting_outcomes": [],
        "known_goals": [],
    }

    context = npc_life.format_npc_context(life)

    assert "Тирса пересказала услышанное" in context
    assert "слух не является фактом" in context
    assert "не выдумывай их исход" in context


def test_day_report_labels_routines_as_usual_not_observed():
    report = npc_life.format_npc_day_report({
        "encounter": None,
        "daily_routines": [{
            "npc_name": "Вель",
            "activity": "проверяет запоры",
            "place": "склады",
        }],
    })

    assert "По привычному распорядку" in report
    assert "Это их обычные дела" in report
    assert "не утверждение, что я лично видел каждого" in report
