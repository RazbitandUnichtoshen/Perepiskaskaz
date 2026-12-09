"""Retrieval of non-canonical creative workshop material for Telegram Skaz.

Creative drafts are inspiration only. They are never merged into book canon,
the lived-world ledger, or confirmed memories by this module.
"""
from functools import lru_cache
from pathlib import Path
import os
import math
import re
import logging

CREATIVE_DIR = Path(os.getenv("SKAZ_CREATIVE_DIR", str(Path(__file__).with_name("creative"))))
log = logging.getLogger("chronicle.creative")
MAX_RESULTS = 5
DEFAULT_LIMIT = 6200

_STOP = {
    "это", "как", "что", "где", "когда", "кто", "или", "для", "при",
    "его", "её", "они", "она", "оно", "ему", "мне", "тебе", "все",
    "всё", "там", "тут", "про", "него", "нее", "нему", "ней", "сам",
    "сама", "свой", "свои", "быть", "есть", "был", "была", "были",
    "вот", "уже", "ещё", "лишь", "только", "тоже", "очень", "просто",
    "the", "and", "for", "with", "from", "that", "this",
}


def _tokens(value):
    result = []
    for token in re.findall(r"[а-яёa-z0-9]{2,}", str(value).lower()):
        if token in _STOP:
            continue
        if re.search(r"[а-яё]", token):
            for suffix in (
                "иями", "ями", "ами", "ого", "ему", "ому", "ыми", "ими",
                "иях", "ать", "ять", "ить", "ешь", "ете", "ишь", "ите",
                "ов", "ев", "ей", "ам", "ям", "ах", "ях", "ом", "ем",
                "ой", "ый", "ий", "ая", "яя", "ое", "ее", "ые", "ие",
                "ую", "юю", "а", "я", "ы", "и", "у", "ю", "е", "о",
            ):
                if len(token) > len(suffix) + 3 and token.endswith(suffix):
                    token = token[:-len(suffix)]
                    break
        result.append(token[:6] if len(token) > 6 else token)
    return result


def _markdown_paths(root):
    return sorted(
        (path for path in root.rglob("*") if path.is_file() and path.suffix.casefold() == ".md"),
        key=lambda path: path.relative_to(root).as_posix().casefold(),
    )


def _creative_file_signature(directory=None):
    root = Path(directory) if directory is not None else CREATIVE_DIR
    if not root.is_dir():
        return (str(root), None)
    rows = []
    for path in _markdown_paths(root):
        try:
            stat = path.stat()
            rows.append((path.relative_to(root).as_posix(), stat.st_mtime_ns, stat.st_size))
        except OSError:
            rows.append((path.relative_to(root).as_posix(), None, None))
    return (str(root), tuple(rows))


def load_creative_docs(directory=None):
    """Load workshop Markdown separately from lore/canon, tolerating one bad file."""
    root = Path(directory) if directory is not None else CREATIVE_DIR
    docs = []
    if not root.is_dir():
        log.warning("Creative workshop directory is missing or not a directory: %s", root)
        return docs
    for path in _markdown_paths(root):
        try:
            docs.append((
                path.relative_to(root).as_posix(),
                path.read_text(encoding="utf-8-sig"),
            ))
        except (OSError, UnicodeError) as error:
            # A malformed draft must not prevent other documents from loading.
            log.warning("Cannot read creative document %s (%s)", path, type(error).__name__)
    return docs


def creative_doc_status(directory=None):
    """Return a safe startup diagnostic without exposing document contents."""
    root = Path(directory) if directory is not None else CREATIVE_DIR
    docs = load_creative_docs(root)
    return {
        "directory": str(root),
        "directory_exists": root.is_dir(),
        "documents_loaded": len(docs),
        "nested_documents": sum(1 for name, _ in docs if "/" in name),
        "empty": not bool(docs),
    }


def _chunks(docs):
    chunks = []
    for name, content in docs:
        # Structured life metadata belongs to creative_life.py, not literary retrieval.
        content = re.sub(
            r"<!--\s*SKAZ_LIFE_STORY\b.*?SKAZ_LIFE_STORY\s*-->",
            "",
            content,
            flags=re.IGNORECASE | re.DOTALL,
        )
        for section in re.split(r"(?=^#{1,3} )", content, flags=re.M):
            section = section.strip()
            if not section:
                continue
            lines = section.splitlines()
            heading = lines[0].lstrip("# ").strip()[:180] if lines else name
            paragraphs = [p.strip() for p in re.split(r"\n\s*\n", section) if p.strip()]
            current = ""
            for paragraph in paragraphs:
                while len(paragraph) > 1500:
                    if current:
                        chunks.append((name, heading, current))
                        current = ""
                    chunks.append((name, heading, paragraph[:1500]))
                    paragraph = paragraph[1400:]
                if current and len(current) + len(paragraph) + 2 > 1500:
                    chunks.append((name, heading, current))
                    current = paragraph
                else:
                    current = (current + "\n\n" + paragraph).strip()
            if current:
                chunks.append((name, heading, current))
    return chunks


@lru_cache(maxsize=2)
def _index(snapshot):
    rows = []
    df = {}
    for name, heading, body in _chunks(snapshot):
        words = _tokens(heading + " " + body)
        counts = {}
        for word in words:
            counts[word] = counts.get(word, 0) + 1
        searchable = (heading + " " + body).lower()
        rows.append((name, heading, body, counts, len(words),
                     frozenset(words), frozenset(_tokens(heading)), searchable))
        for word in counts:
            df[word] = df.get(word, 0) + 1
    total = len(rows)
    average = sum(row[4] for row in rows) / max(1, total)
    return tuple(rows), df, total, average


def relevant_creative(query, docs=None, limit=DEFAULT_LIMIT):
    """Return a small ranked set of draft-only passages, or an empty string."""
    query_tokens = _tokens(query)
    if not query_tokens:
        return ""
    source = refresh_creative_docs() if docs is None else docs
    snapshot = tuple((str(name), str(body)) for name, body in source)
    rows, df, total, average = _index(snapshot)
    if not rows:
        return ""
    qcounts = {}
    for word in query_tokens:
        qcounts[word] = qcounts.get(word, 0) + 1
    phrase = re.sub(r"\s+", " ", str(query).lower()).strip()
    generic_terms = {"сказ", "расска", "истор", "приключ", "день", "новост", "говор", "знат"}
    exact_terms = {word for word in query_tokens if len(word) >= 5 and word not in generic_terms}
    ranked = []
    for name, heading, body, counts, length, words, heading_words, searchable in rows:
        score = 0.0
        for word, frequency in qcounts.items():
            tf = counts.get(word, 0)
            if not tf:
                continue
            inverse = math.log(1 + (total - df.get(word, 0) + 0.5) /
                               (df.get(word, 0) + 0.5))
            normalized = (tf * 2.2) / (
                tf + 1.2 * (0.25 + 0.75 * length / max(1, average))
            )
            score += inverse * normalized * min(frequency, 2)
        score += 7.0 * len(exact_terms & words)
        score += 2.0 * len(set(query_tokens) & heading_words)
        # English filenames can otherwise hide high-value Russian relationship
        # references behind newer, longer stories in the top-five cutoff.
        if re.search(r"отнош|друж|довер|обид|знаком|сближ", phrase):
            if any(marker in name.casefold() for marker in (
                "relationship", "social_circle", "npc_agency", "npc_identity"
            )):
                score += 14.0
        if len(phrase) >= 8 and phrase in searchable:
            score += 4.0
        if score >= 1.2:
            ranked.append((score, name, heading, body))
    ranked.sort(key=lambda item: (-item[0], item[1], item[2]))

    output = []
    used = 0
    seen = set()
    for _score, name, heading, body in ranked:
        identity = (name, heading, body[:100])
        if identity in seen:
            continue
        piece = f"[{name} — {heading}]\n{body}"
        if used + len(piece) > limit:
            continue
        output.append(piece)
        used += len(piece)
        seen.add(identity)
        if len(output) >= MAX_RESULTS:
            break
    if not output:
        return ""
    return (
        "ВАЖНО: ниже только НЕУТВЕРЖДЁННЫЕ материалы творческой мастерской. "
        "Это идеи и черновики, а не книжный канон и не события, уже пережитые "
        "Сказом. Используй их лишь как источник вдохновения для подходящего "
        "сюжета или манеры. Не утверждай, что персонаж, знакомство, событие или "
        "последствие уже существуют в его биографии. Это становится фактом "
        "только после реального исполнения и отдельной записи в летописи. "
        "Не переноси содержание черновиков в память и не исправляй ими канон.\n\n"
        + "\n\n---\n\n".join(output)
    )


def refresh_creative_docs(directory=None):
    """Reload Markdown only when the workshop file set or a file's metadata changes."""
    global CREATIVE_DOCS, _CREATIVE_SIGNATURE
    root = Path(directory) if directory is not None else CREATIVE_DIR
    # Explicit alternate roots are read independently and must not replace the
    # process-wide workshop snapshot used by ordinary dialogue retrieval.
    if root != CREATIVE_DIR:
        return load_creative_docs(root)
    signature = _creative_file_signature(root)
    if signature == _CREATIVE_SIGNATURE:
        return CREATIVE_DOCS
    CREATIVE_DOCS = load_creative_docs(root)
    _CREATIVE_SIGNATURE = signature
    if CREATIVE_DOCS:
        log.info("Creative workshop refreshed: %s Markdown documents from %s",
                 len(CREATIVE_DOCS), root)
    else:
        log.error("Creative workshop unavailable or empty: %s", root)
    return CREATIVE_DOCS


CREATIVE_DOCS = load_creative_docs()
_CREATIVE_SIGNATURE = _creative_file_signature(CREATIVE_DIR)
