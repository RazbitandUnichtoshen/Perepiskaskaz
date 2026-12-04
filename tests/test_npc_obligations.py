from concurrent.futures import ThreadPoolExecutor

import storage


def _prepare_db(monkeypatch, tmp_path):
    monkeypatch.setattr(storage, "DB", tmp_path / "obligations.sqlite3")
    storage.init_db()
    with storage.connect() as conn:
        conn.execute(
            """
            INSERT INTO skaz_npc_relationships
                (npc_id, npc_name, encounters, first_day, last_day, last_location, bond, trust)
            VALUES ('rem', 'Рем', 1, 1, 1, 'Кагалот', 'знакомый', 0)
            """
        )
        conn.execute(
            """
            INSERT INTO skaz_npc_relationships
                (npc_id, npc_name, encounters, first_day, last_day, last_location, bond, trust)
            VALUES ('tirsa', 'Тирса', 1, 1, 1, 'Кагалот', 'знакомая', 0)
            """
        )


def _create_request(npc_id="rem", day=2):
    with storage.connect() as conn:
        cursor = conn.execute(
            """
            INSERT INTO skaz_npc_events
                (npc_id, npc_name, day_index, event_type, title, body, status, created_at, location)
            VALUES (?, ?, ?, 'request', 'Просьба', 'Помочь с делом', 'pending', '2026-12-04T00:00:00+00:00', 'Кагалот')
            """,
            (npc_id, "Рем" if npc_id == "rem" else "Тирса", day),
        )
        return cursor.lastrowid


def test_parallel_promise_creation_produces_one_open_promise(monkeypatch, tmp_path):
    _prepare_db(monkeypatch, tmp_path)
    event_id = _create_request()

    def create(index):
        return storage.create_skaz_npc_promise(
            event_id, f"Обещание {index}", f"2026-12-04T00:00:{index:02d}+00:00"
        )

    with ThreadPoolExecutor(max_workers=8) as pool:
        promises = list(pool.map(create, range(8)))

    ids = {promise["id"] for promise in promises if promise}
    assert len(ids) == 1
    assert all(promise and promise["npc_id"] == "rem" for promise in promises)
    with storage.connect() as conn:
        assert conn.execute(
            "SELECT COUNT(*) FROM skaz_npc_promises WHERE event_id=? AND status='open'",
            (event_id,),
        ).fetchone()[0] == 1
        assert conn.execute(
            "SELECT status FROM skaz_npc_events WHERE id=?", (event_id,)
        ).fetchone()["status"] == "accepted"


def test_promise_resolution_is_idempotent_and_stays_with_its_npc(monkeypatch, tmp_path):
    _prepare_db(monkeypatch, tmp_path)
    event_id = _create_request("tirsa", day=3)
    promise = storage.create_skaz_npc_promise(
        event_id, "Вернуть карту", "2026-12-04T00:00:00+00:00"
    )

    assert promise["npc_id"] == "tirsa"
    assert storage.resolve_skaz_npc_promise(
        promise["id"], "kept", "2026-12-04T01:00:00+00:00"
    )
    assert not storage.resolve_skaz_npc_promise(
        promise["id"], "broken", "2026-12-04T02:00:00+00:00"
    )

    with storage.connect() as conn:
        trusts = {
            row["npc_id"]: row["trust"]
            for row in conn.execute(
                "SELECT npc_id, trust FROM skaz_npc_relationships"
            )
        }
        deeds = conn.execute(
            "SELECT npc_id, deed_type, trust_delta FROM skaz_npc_deeds"
        ).fetchall()
        event_status = conn.execute(
            "SELECT status FROM skaz_npc_events WHERE id=?", (event_id,)
        ).fetchone()["status"]

    assert trusts == {"rem": 0, "tirsa": 2}
    assert len(deeds) == 1
    assert (deeds[0]["npc_id"], deeds[0]["deed_type"], deeds[0]["trust_delta"]) == (
        "tirsa", "kept", 2
    )
    assert event_status == "resolved"


def test_debt_settlement_is_idempotent_and_preserves_debtor(monkeypatch, tmp_path):
    _prepare_db(monkeypatch, tmp_path)
    skaz_debt = storage.create_skaz_npc_debt(
        "rem", "skaz", "Вернуть книгу", "2026-12-04T00:00:00+00:00"
    )
    npc_debt = storage.create_skaz_npc_debt(
        "tirsa", "npc", "Вернуть ключ", "2026-12-04T00:00:00+00:00"
    )

    assert storage.settle_skaz_npc_debt(
        skaz_debt["id"], "2026-12-04T01:00:00+00:00"
    )
    assert not storage.settle_skaz_npc_debt(
        skaz_debt["id"], "2026-12-04T02:00:00+00:00"
    )
    assert storage.settle_skaz_npc_debt(
        npc_debt["id"], "2026-12-04T01:00:00+00:00"
    )
    assert not storage.settle_skaz_npc_debt(
        npc_debt["id"], "2026-12-04T02:00:00+00:00"
    )

    with storage.connect() as conn:
        trusts = {
            row["npc_id"]: row["trust"]
            for row in conn.execute(
                "SELECT npc_id, trust FROM skaz_npc_relationships"
            )
        }
        deeds = conn.execute(
            "SELECT npc_id, description, trust_delta FROM skaz_npc_deeds ORDER BY id"
        ).fetchall()

    assert trusts == {"rem": 1, "tirsa": 1}
    assert len(deeds) == 2
    assert "Сказ вернул" in deeds[0]["description"]
    assert "Тирса вернул Сказу" in deeds[1]["description"]
    assert all(row["trust_delta"] == 1 for row in deeds)
