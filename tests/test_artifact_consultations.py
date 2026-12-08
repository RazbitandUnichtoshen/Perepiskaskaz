import storage


def setup_db(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DB", tmp_path / "artifact-consultations.db")
    storage.init_db()


def test_artifact_advice_is_linked_to_exact_reply_and_isolated_by_person_and_chat(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    prompt = storage.create_skaz_artifact_consultation_prompt(
        -1001, 41, "black_glass_slab", 9001, "day-3"
    )
    assert prompt["status"] == "awaiting_advice"
    assert storage.get_pending_skaz_artifact_consultation(-1001, 41, 9001)["id"] == prompt["id"]
    assert storage.get_pending_skaz_artifact_consultation(-1001, 42, 9001) is None
    assert storage.get_pending_skaz_artifact_consultation(-1002, 41, 9001) is None

    advice = storage.record_skaz_artifact_advice(
        prompt["id"], "Не разбирай её сразу. Сначала осмотри края и найди мастера.", "day-4"
    )
    assert advice["status"] == "advice_received"
    assert advice["advice"].startswith("Не разбирай")
    assert storage.get_latest_open_skaz_artifact_consultation(-1001, 41)["id"] == prompt["id"]
    assert storage.get_skaz_artifact_consultations(-1001, 42) == []


def test_artifact_decision_and_later_outcome_are_persistent_and_idempotent(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    prompt = storage.create_skaz_artifact_consultation_prompt(
        41, 41, "black_glass_slab", 9002, "day-3"
    )
    storage.record_skaz_artifact_advice(prompt["id"], "Сначала найди мастера.", "day-4")

    decision = storage.resolve_skaz_artifact_consultation(
        prompt["id"], "Я принимаю совет: сначала покажу дощечку мастеру.", 7, "day-7",
        decision_type="accepted", action_key="show_to_bookbinder",
    )
    assert decision["status"] == "considered"
    assert decision["followup_day"] == 10
    assert decision["decision_type"] == "accepted"
    assert decision["action_key"] == "show_to_bookbinder"
    assert storage.resolve_skaz_artifact_consultation(
        prompt["id"], "Повторное решение не должно переписать первое.", 8, "day-8"
    )["decision_reply"] == "Я принимаю совет: сначала покажу дощечку мастеру."
    assert storage.get_due_skaz_artifact_actions(9) == []
    pending_action = storage.get_due_skaz_artifact_actions(10)
    assert len(pending_action) == 1
    assert pending_action[0]["id"] == prompt["id"]
    storage.mark_skaz_artifact_action_applied(
        prompt["id"], "Рем осмотрел дощечку, не вскрывая корпус.", 10, "day-10"
    )
    due = storage.get_due_skaz_artifact_consultations(41, 41, 10)
    assert len(due) == 1
    assert due[0]["world_outcome"].startswith("Рем осмотрел")

    outcome = storage.complete_skaz_artifact_consultation_outcome(
        prompt["id"], "Рем осмотрел дощечку, не вскрывая корпус.", 10, "day-10"
    )
    assert outcome["status"] == "outcome_reported"
    assert storage.get_due_skaz_artifact_consultations(41, 41, 20) == []
    assert storage.complete_skaz_artifact_consultation_outcome(
        prompt["id"], "Нельзя переписать уже рассказанный итог.", 20, "day-20"
    )["outcome_reply"] == "Мастер осмотрел края, но не стал вскрывать корпус."



def test_decision_classifier_and_world_consequence_are_deterministic_and_idempotent(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    import interworld_research as research

    artifact = research.advance_interworld_artifact(
        3, {"location": "Сухой Поворот", "region": "западные дороги"}, {}, "day-3"
    )
    prompt = storage.create_skaz_artifact_consultation_prompt(41, 41, artifact["id"], 9030, "day-3")
    storage.record_skaz_artifact_advice(prompt["id"], "Сначала покажи Рему, не вскрывай.", "day-3")
    decision = research.classify_artifact_decision(
        artifact["id"], "Я принимаю совет: сначала покажу дощечку Рему, а вскрывать не стану."
    )
    assert decision == {"decision_type": "accepted", "action_key": "show_to_bookbinder"}
    storage.resolve_skaz_artifact_consultation(
        prompt["id"], "Я принимаю совет: сначала покажу дощечку Рему, а вскрывать не стану.",
        3, "day-3", **decision
    )
    assert research.advance_interworld_artifact_actions(5, "day-5") == []

    original_mark = research.mark_skaz_artifact_action_applied
    failed = {"value": False}

    def fail_once_after_world_save(*args, **kwargs):
        if not failed["value"]:
            failed["value"] = True
            raise RuntimeError("simulated stop after artifact world-state save")
        return original_mark(*args, **kwargs)

    monkeypatch.setattr(research, "mark_skaz_artifact_action_applied", fail_once_after_world_save)
    try:
        research.advance_interworld_artifact_actions(6, "day-6")
    except RuntimeError as error:
        assert "simulated stop" in str(error)
    else:
        raise AssertionError("the simulated crash should interrupt the SQL checkpoint")

    monkeypatch.setattr(research, "mark_skaz_artifact_action_applied", original_mark)
    events = research.advance_interworld_artifact_actions(7, "day-7")
    assert len(events) == 1
    current = research.get_interworld_artifacts()[0]
    assert len(current["research_log"]) == 1
    assert current["last_action_key"] == "show_to_bookbinder"
    assert "Рем осмотрел" in current["research_status"]
    assert research.advance_interworld_artifact_actions(8, "day-8") == []
    assert len(research.get_interworld_artifacts()[0]["research_log"]) == 1
    due = storage.get_due_skaz_artifact_consultations(41, 41, 8)
    assert len(due) == 1
    assert due[0]["action_applied_day"] == 7


def test_rejected_artifact_advice_becomes_a_real_no_action_decision():
    from interworld_research import classify_artifact_decision
    result = classify_artifact_decision(
        "black_glass_slab", "Я не последую этому совету: не стану вскрывать дощечку."
    )
    assert result == {"decision_type": "rejected", "action_key": "leave_untouched"}


def test_unclear_decision_does_not_apply_an_unapproved_action():
    from interworld_research import classify_artifact_decision
    result = classify_artifact_decision("black_glass_slab", "Я пока подумаю.")
    assert result == {"decision_type": "unclear", "action_key": "leave_untouched"}


def test_only_one_open_artifact_question_per_person_and_chat(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    first = storage.create_skaz_artifact_consultation_prompt(41, 41, "black_glass_slab", 9010, "day-3")
    assert first is not None
    assert storage.create_skaz_artifact_consultation_prompt(41, 41, "single_earpiece", 9011, "day-11") is None
    assert storage.create_skaz_artifact_consultation_prompt(41, 42, "single_earpiece", 9012, "day-11") is not None
    assert storage.create_skaz_artifact_consultation_prompt(-100, 41, "single_earpiece", 9013, "day-11") is not None


def test_forgetting_person_data_also_removes_private_artifact_advice(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    prompt = storage.create_skaz_artifact_consultation_prompt(41, 41, "black_glass_slab", 9020, "day-3")
    storage.record_skaz_artifact_advice(prompt["id"], "Сначала осмотри предмет.", "day-4")
    assert storage.forget_person_data(41) == 0
    assert storage.get_skaz_artifact_consultations(41, 41) == []


def test_artifact_prompt_detection_requires_exact_item_name_and_question(monkeypatch):
    import bot
    item = {"id": "black_glass_slab", "name": "Чёрная стеклянная дощечка"}
    monkeypatch.setattr(bot, "get_interworld_artifacts", lambda: [item])
    assert bot._artifact_question_candidate("Что скажешь о находке «Чёрная стеклянная дощечка»?") == item
    assert bot._artifact_question_candidate("Нашёл Чёрную стеклянную дощечку.") is None
    assert bot._artifact_question_candidate("Как думаешь, что это за вещь?") is None
