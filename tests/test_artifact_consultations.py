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
        prompt["id"], "Я послушаюсь и сначала покажу дощечку мастеру.", 7, "day-7"
    )
    assert decision["status"] == "considered"
    assert decision["followup_day"] == 10
    assert storage.resolve_skaz_artifact_consultation(
        prompt["id"], "Повторное решение не должно переписать первое.", 8, "day-8"
    )["decision_reply"] == "Я послушаюсь и сначала покажу дощечку мастеру."
    assert storage.get_due_skaz_artifact_consultations(41, 41, 9) == []
    due = storage.get_due_skaz_artifact_consultations(41, 41, 10)
    assert len(due) == 1
    assert due[0]["id"] == prompt["id"]

    outcome = storage.complete_skaz_artifact_consultation_outcome(
        prompt["id"], "Мастер осмотрел края, но не стал вскрывать корпус.", 10, "day-10"
    )
    assert outcome["status"] == "outcome_reported"
    assert storage.get_due_skaz_artifact_consultations(41, 41, 20) == []
    assert storage.complete_skaz_artifact_consultation_outcome(
        prompt["id"], "Нельзя переписать уже рассказанный итог.", 20, "day-20"
    )["outcome_reply"] == "Мастер осмотрел края, но не стал вскрывать корпус."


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
