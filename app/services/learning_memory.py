import re

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.memory_entry import MemoryEntry

_MAX_STORE_USER = 4000
_MAX_STORE_REPLY = 8000
_MAX_KEYWORDS_LEN = 600
_RECALL_SCAN = 300
_MAX_ROWS = 2000
_PRUNE_TO = 1600


def _tokenize(text: str) -> set[str]:
    return {t for t in re.split(r"[^\wáéíóúñ]+", text.lower()) if len(t) > 2}


def _keywords_from_message(message: str) -> str:
    tokens = sorted(_tokenize(message))
    return ",".join(tokens)[:_MAX_KEYWORDS_LEN]


def recall_for_context(
    db: Session, user_message: str, conversation_id: str | None, limit: int = 5
) -> tuple[str, int]:
    """Recupera fragmentos de memoria similares por solapamiento léxico (sin modelo externo)."""
    tokens = _tokenize(user_message)
    if not tokens:
        return "", 0

    rows = (
        db.query(MemoryEntry)
        .order_by(MemoryEntry.id.desc())
        .limit(_RECALL_SCAN)
        .all()
    )
    if not rows:
        return "", 0

    scored: list[tuple[int, MemoryEntry]] = []
    for m in rows:
        msg_tokens = _tokenize(m.user_message)
        kw_tokens = {k.strip() for k in m.keywords.split(",") if len(k.strip()) > 2}
        overlap = len(tokens & msg_tokens) * 3 + len(tokens & kw_tokens) * 2
        if conversation_id and m.conversation_id == conversation_id:
            overlap = int(overlap * 0.4)
        if overlap > 0:
            scored.append((overlap, m))

    scored.sort(key=lambda x: -x[0])
    picked = [m for _, m in scored[:limit]]
    if not picked:
        return "", 0

    blocks: list[str] = []
    for m in picked:
        u = m.user_message.strip().replace("\n", " ")
        if len(u) > 320:
            u = u[:317] + "…"
        a = m.assistant_reply.strip().replace("\n", " ")
        if len(a) > 500:
            a = a[:497] + "…"
        blocks.append(f"Pregunta previa: {u}\nRespuesta previa (resumen): {a}")
    return "\n\n---\n\n".join(blocks), len(picked)


def persist_interaction(db: Session, conversation_id: str, user_message: str, assistant_reply: str) -> None:
    """Guarda la interacción para enriquecer contextos futuros."""
    entry = MemoryEntry(
        conversation_id=conversation_id,
        user_message=user_message[:_MAX_STORE_USER],
        assistant_reply=assistant_reply[:_MAX_STORE_REPLY],
        keywords=_keywords_from_message(user_message),
    )
    db.add(entry)
    _prune_if_needed(db)


def _prune_if_needed(db: Session) -> None:
    cnt = db.query(func.count(MemoryEntry.id)).scalar()
    if cnt is None or cnt <= _MAX_ROWS:
        return
    excess_ids = (
        db.query(MemoryEntry.id)
        .order_by(MemoryEntry.id.asc())
        .limit(int(cnt - _PRUNE_TO))
        .all()
    )
    ids = [i[0] for i in excess_ids]
    if ids:
        db.query(MemoryEntry).filter(MemoryEntry.id.in_(ids)).delete(synchronize_session=False)


def count_memories(db: Session) -> int:
    n = db.query(func.count(MemoryEntry.id)).scalar()
    return int(n or 0)
