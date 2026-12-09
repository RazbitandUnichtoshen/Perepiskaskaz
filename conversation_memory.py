"""Structured, evidence-linked continuity memory for Skaz conversations."""
import re

# Personal sensitive context is intentionally separate from group memory.
# Only facts explicitly shared by the person may be retained; never infer a diagnosis.
PERSONAL_MEMORY_POLICY = (
    "Личная память: сохраняй кратко и точно важные сведения, которыми человек сам "
    "поделился о физическом и психическом здоровье, диагнозах, лечении, лекарствах, "
    "симптомах, переживаниях и кризисах, если это нужно для непрерывности общения и "
    "бережной поддержки. Не делай медицинских выводов, не ставь диагнозов и не "
    "добавляй предположений. Не превращай запись в подробное медицинское досье: "
    "сохраняй только необходимый контекст и предпочтения поддержки. Эти сведения "
    "разрешены только в private_context и личной continuity. Никогда не копируй их "
    "в group_context, групповую память, групповые инициативы или ответы другим людям. "
    "Не сохраняй пароли, токены, коды доступа и финансовые секреты."
)

GROUP_MEMORY_POLICY = (
    "Групповая память: не сохраняй и не раскрывай личные сведения о здоровье, "
    "психическом состоянии, диагнозах, лечении, лекарствах, симптомах, травмах, "
    "кризисах, отношениях, семье, финансах или личных признаниях. Такие сведения "
    "остаются только в личной памяти конкретного человека."
)

CATEGORIES = {
    "open_threads": {"open", "resolved", "tentative"},
    "commitments": {"open", "completed", "cancelled", "tentative"},
    "advice": {"offered", "considering", "tried", "helpful", "not_helpful", "superseded", "tentative"},
    "unresolved_questions": {"open", "answered", "tentative"},
    "preferences": {"confirmed", "tentative", "superseded"},
    "corrections": {"confirmed", "tentative"},
    "important_context": {"confirmed", "tentative", "superseded"},
}

SOURCE_KINDS = {
    "direct_user", "skaz_reply", "explicit_correction",
    "inference", "third_party_report", "legacy_unclassified",
}



def build_continuity_query(current_message, recent_context="", context_limit=1000):
    """Keep short follow-ups connected to the topic already being discussed."""
    current = re.sub(r"\s+", " ", str(current_message or "")).strip()
    context = str(recent_context or "").strip()
    try:
        limit = max(0, min(int(context_limit), 2000))
    except (TypeError, ValueError):
        limit = 1000
    if limit:
        context = context[-limit:]
    else:
        context = ""
    if not context:
        return current[:2400]
    # The current message stays last so downstream tokenizers always see it.
    return f"{context}\n{current}"[-2400:]


def empty_continuity():
    return {key: [] for key in CATEGORIES}


def parse_continuity(value, valid_evidence_ids):
    """Accept only bounded, typed memory entries tied to messages in this batch."""
    if not isinstance(value, dict):
        return empty_continuity()
    valid = {str(item) for item in valid_evidence_ids}
    result = empty_continuity()
    for category, statuses in CATEGORIES.items():
        items = value.get(category, [])
        if not isinstance(items, list):
            continue
        for item in items[:30]:
            if not isinstance(item, dict):
                continue
            text = re.sub(r"\s+", " ", str(item.get("text", ""))).strip()[:500]
            if not text:
                continue
            evidence = item.get("evidence_ids", [])
            if not isinstance(evidence, list):
                continue
            evidence = list(dict.fromkeys(str(x) for x in evidence if str(x) in valid))[:12]
            if not evidence:
                continue
            status = item.get("status", "tentative")
            # Model output is untrusted JSON: arrays/objects are unhashable and
            # must not crash the background memory worker.
            if not isinstance(status, str) or status not in statuses:
                status = "tentative"
            source_kind = item.get("source_kind", "legacy_unclassified")
            if not isinstance(source_kind, str) or source_kind not in SOURCE_KINDS:
                source_kind = "legacy_unclassified"
            if source_kind in {"direct_user", "explicit_correction", "third_party_report"}:
                evidence = [value for value in evidence if value.startswith("db:")]
            elif source_kind == "skaz_reply":
                evidence = [value for value in evidence if value.startswith("reply:")]
            if not evidence:
                continue
            if category == "corrections" and source_kind != "explicit_correction":
                continue
            if category == "important_context" and source_kind not in {"direct_user", "legacy_unclassified"}:
                continue
            if category == "preferences" and source_kind not in {"direct_user", "explicit_correction", "inference", "legacy_unclassified"}:
                continue
            if category == "unresolved_questions" and source_kind not in {"direct_user", "legacy_unclassified"}:
                continue
            if category == "advice":
                # Advice is recorded only when Skaz actually gave it; outcomes
                # require the person's own later report, never a model inference.
                if status == "offered" and source_kind != "skaz_reply":
                    status = "tentative"
                elif status not in {"offered", "tentative"} and source_kind not in {
                    "direct_user", "explicit_correction"
                }:
                    status = "tentative"
            if source_kind in {"inference", "third_party_report", "legacy_unclassified"}:
                status = "tentative"
            entry = {
                "text": text,
                "status": status,
                "source_kind": source_kind,
                "evidence_ids": evidence,
            }
            scope = re.sub(r"\s+", " ", str(item.get("scope", ""))).strip()[:100]
            if scope:
                entry["scope"] = scope
            result[category].append(entry)
    return result


def merge_continuity(previous, incoming, per_category_limit=80):
    """Preserve old threads; only explicit new evidence may change their state."""
    previous = previous if isinstance(previous, dict) else {}
    incoming = incoming if isinstance(incoming, dict) else {}
    merged = {}
    for category, statuses in CATEGORIES.items():
        by_key = {}
        order = []
        for source in (previous.get(category, []), incoming.get(category, [])):
            if not isinstance(source, list):
                continue
            for item in source:
                if not isinstance(item, dict):
                    continue
                text = re.sub(r"\s+", " ", str(item.get("text", ""))).strip()[:500]
                if not text:
                    continue
                scope = re.sub(r"\s+", " ", str(item.get("scope", ""))).strip()[:100]
                # Identical wording can refer to different projects.
                key = f"{scope.casefold()}::{text.casefold()}" if scope else text.casefold()
                status = item.get("status", "tentative")
                if not isinstance(status, str) or status not in statuses:
                    status = "tentative"
                source_kind = item.get("source_kind", "legacy_unclassified")
                if not isinstance(source_kind, str) or source_kind not in SOURCE_KINDS:
                    source_kind = "legacy_unclassified"
                if category == "advice":
                    if status == "offered" and source_kind != "skaz_reply":
                        status = "tentative"
                    elif status not in {"offered", "tentative"} and source_kind not in {
                        "direct_user", "explicit_correction"
                    }:
                        status = "tentative"
                if source_kind in {"inference", "third_party_report", "legacy_unclassified"}:
                    status = "tentative"
                evidence = item.get("evidence_ids", [])
                if not isinstance(evidence, list):
                    evidence = []
                if key not in by_key:
                    by_key[key] = {
                        "text": text, "status": status,
                        "source_kind": source_kind, "evidence_ids": [],
                    }
                    if scope:
                        by_key[key]["scope"] = scope
                    order.append(key)
                target = by_key[key]
                # A model may repeat a confirmed item as an inference or an
                # uncertain guess. Such a repetition must not downgrade trusted
                # evidence or change its provenance. Only direct statements,
                # explicit corrections, and Skaz's own replies can change state.
                trusted_sources = {"direct_user", "explicit_correction", "skaz_reply"}
                trusted_incoming = source_kind in trusted_sources
                trusted_existing = target["source_kind"] in trusted_sources
                if category == "advice":
                    trusted_incoming = (
                        (status == "offered" and source_kind == "skaz_reply")
                        or (
                            status in {"considering", "tried", "helpful", "not_helpful", "superseded"}
                            and source_kind in {"direct_user", "explicit_correction"}
                        )
                    )
                    # Re-reading an old assistant reply must not erase a later
                    # user-reported outcome for the same advice.
                    if status == "offered" and target["status"] not in {"tentative", "offered"}:
                        trusted_incoming = False
                if status in statuses and status != "tentative":
                    if trusted_incoming or not trusted_existing:
                        target["status"] = status
                elif status == "tentative" and not trusted_existing:
                    target["status"] = status
                if trusted_incoming or (
                    source_kind != "legacy_unclassified" and not trusted_existing
                ):
                    target["source_kind"] = source_kind
                for evidence_id in evidence:
                    evidence_id = str(evidence_id)
                    if evidence_id not in target["evidence_ids"] and len(target["evidence_ids"]) < 20:
                        target["evidence_ids"].append(evidence_id)
        merged[category] = [by_key[key] for key in order[-per_category_limit:]]
    return merged


def relevant_continuity(memory, query, limit=8):
    """Return relevant open loops and durable preferences for a private-chat prompt."""
    memory = memory if isinstance(memory, dict) else {}
    tokens = set(re.findall(r"[a-zа-яё0-9]{3,}", str(query).casefold()))
    ranked = []
    for category, statuses in CATEGORIES.items():
        items = memory.get(category, [])
        if not isinstance(items, list):
            continue
        for item in items:
            if not isinstance(item, dict):
                continue
            status = item.get("status")
            if not isinstance(status, str) or status not in statuses:
                continue
            if category == "open_threads" and status == "resolved":
                continue
            if category == "commitments" and status in {"completed", "cancelled"}:
                continue
            if category == "unresolved_questions" and status == "answered":
                continue
            if category in {"preferences", "important_context"} and status == "superseded":
                continue
            if category == "advice" and status == "superseded":
                continue
            text = str(item.get("text", "")).strip()
            if not text:
                continue
            scope = re.sub(r"\s+", " ", str(item.get("scope", ""))).strip()[:100]
            scope_tokens = set(re.findall(r"[a-zа-яё0-9]{3,}", scope.casefold()))
            text_tokens = set(re.findall(r"[a-zа-яё0-9]{3,}", text.casefold()))
            overlap = len(tokens & text_tokens)
            scope_overlap = len(tokens & scope_tokens)
            generic_scope_words = {"проект", "проекта", "задача", "тема", "работа", "разработка", "приложение", "система"}
            distinctive_scope_tokens = scope_tokens - generic_scope_words
            requested_scope_tokens = tokens - generic_scope_words
            # A named project narrows retrieval to that project's records.
            if distinctive_scope_tokens and requested_scope_tokens & distinctive_scope_tokens:
                pass
            elif scope and any(
                tokens & (other_scope_tokens - generic_scope_words)
                for other_scope_tokens in (
                    set(re.findall(r"[a-zа-яё0-9]{3,}", str(other.get("scope", "")).casefold()))
                    for other_category in CATEGORIES
                    for other in (memory.get(other_category, []) if isinstance(memory.get(other_category, []), list) else [])
                    if isinstance(other, dict) and str(other.get("scope", "")).strip()
                )
            ):
                continue
            priority = 4 if category == "corrections" else (
                3 if category == "important_context" else
                (2 if category in {"commitments", "open_threads", "unresolved_questions", "advice"} else 1)
            )
            if overlap or scope_overlap:
                source_kind = item.get("source_kind", "legacy_unclassified")
                if not isinstance(source_kind, str) or source_kind not in SOURCE_KINDS:
                    source_kind = "legacy_unclassified"
                provenance = {
                    "direct_user": "со слов собеседника",
                    "skaz_reply": "из прежнего ответа Сказа",
                    "explicit_correction": "явная поправка собеседника",
                    "inference": "предположение, не факт",
                    "third_party_report": "пересказ, не подтверждённый напрямую",
                    "legacy_unclassified": "старый источник не классифицирован; не утверждай как факт",
                }[source_kind]
                ranked.append((overlap * 3 + scope_overlap * 5 + priority, category, text, provenance, status, scope))
    # A very short follow-up ("и дальше?", "ну и?", "что теперь?") may
    # contain no topical words. In that case, keep the newest active thread
    # visible instead of silently dropping continuity altogether.
    if not ranked:
        fallback = []
        for category in ("open_threads", "commitments", "unresolved_questions", "advice"):
            items = memory.get(category, [])
            if not isinstance(items, list):
                continue
            for item in reversed(items):
                if not isinstance(item, dict):
                    continue
                status = item.get("status")
                if not isinstance(status, str) or status not in CATEGORIES[category]:
                    continue
                if category == "open_threads" and status not in {"open", "tentative"}:
                    continue
                if category == "commitments" and status not in {"open", "tentative"}:
                    continue
                if category == "unresolved_questions" and status not in {"open", "tentative"}:
                    continue
                if category == "advice" and status == "superseded":
                    continue
                text = str(item.get("text", "")).strip()
                if not text:
                    continue
                source_kind = item.get("source_kind", "legacy_unclassified")
                if not isinstance(source_kind, str) or source_kind not in SOURCE_KINDS:
                    source_kind = "legacy_unclassified"
                provenance = {
                    "direct_user": "со слов собеседника",
                    "skaz_reply": "из прежнего ответа Сказа",
                    "explicit_correction": "явная поправка собеседника",
                    "inference": "предположение, не факт",
                    "third_party_report": "пересказ, не подтверждённый напрямую",
                    "legacy_unclassified": "старый источник не классифицирован; не утверждай как факт",
                }[source_kind]
                fallback.append((category, text, provenance, status))
                if len(fallback) >= 3:
                    break
            if len(fallback) >= 3:
                break
        if fallback:
            return [
                f"[{category}; {status}; {provenance}] {text}"
                for category, text, provenance, status in fallback
            ]

    ranked.sort(key=lambda row: (-row[0], row[1], row[2]))
    return [
        f"[{f'scope: {scope}; ' if scope else ''}{category}; {status}; {provenance}] {text}"
        for _, category, text, provenance, status, scope
        in ranked[:max(1, min(int(limit), 12))]
    ]


def format_continuity(memory, query, limit=8):
    lines = relevant_continuity(memory, query, limit)
    return "\n".join(lines) if lines else "Подходящих незавершённых тем или устойчивых предпочтений пока нет."
