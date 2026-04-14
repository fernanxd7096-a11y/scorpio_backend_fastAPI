"""Sistema de aprendizaje por errores.

SCORPIO aprende de sus equivocaciones:
1. El usuario puede marcar una respuesta como incorrecta y dar la corrección
2. Las correcciones se indexan y se buscan en futuras preguntas similares
3. La IA se "autocorrige" cuando detecta que una pregunta similar tuvo errores antes
4. Se lleva un score de confianza basado en feedback histórico
"""

from __future__ import annotations

import re
from datetime import datetime, timezone

from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.models.conversation import (
    Conversation,
    ConversationMessage,
    ErrorCorrection,
)


def _tokenize(text: str) -> set[str]:
    return {t for t in re.split(r"[^\wáéíóúñ]+", text.lower()) if len(t) > 2}


def _keywords_from_text(text: str) -> str:
    tokens = sorted(_tokenize(text))
    return ",".join(tokens)[:600]


# ── Correcciones ──────────────────────────────────────────────────────
def save_correction(
    db: Session,
    conversation_id: str,
    original_question: str,
    wrong_answer: str,
    correct_answer: str,
) -> ErrorCorrection:
    """Guarda una corrección del usuario para aprendizaje futuro."""
    ec = ErrorCorrection(
        conversation_id=conversation_id,
        original_question=original_question[:4000],
        wrong_answer=wrong_answer[:8000],
        correct_answer=correct_answer[:8000],
        keywords=_keywords_from_text(original_question),
    )
    db.add(ec)
    db.flush()
    return ec


def find_relevant_corrections(
    db: Session, question: str, limit: int = 3
) -> list[ErrorCorrection]:
    """Busca correcciones previas relevantes a la pregunta actual."""
    tokens = _tokenize(question)
    if not tokens:
        return []

    # Buscar por keywords
    like_clauses = [ErrorCorrection.keywords.ilike(f"%{t}%") for t in tokens]
    like_clauses += [ErrorCorrection.original_question.ilike(f"%{t}%") for t in tokens]

    candidates = (
        db.query(ErrorCorrection)
        .filter(or_(*like_clauses))
        .order_by(ErrorCorrection.id.desc())
        .limit(30)
        .all()
    )

    if not candidates:
        return []

    # Scoring por overlap
    scored: list[tuple[int, ErrorCorrection]] = []
    for ec in candidates:
        ec_tokens = _tokenize(ec.original_question)
        kw_tokens = {k.strip() for k in ec.keywords.split(",") if len(k.strip()) > 2}
        overlap = len(tokens & ec_tokens) * 3 + len(tokens & kw_tokens) * 2
        if overlap > 2:
            scored.append((overlap, ec))

    scored.sort(key=lambda x: -x[0])
    return [ec for _, ec in scored[:limit]]


def corrections_to_context(corrections: list[ErrorCorrection]) -> str:
    """Convierte correcciones a contexto para el prompt."""
    if not corrections:
        return ""
    blocks: list[str] = []
    for ec in corrections:
        blocks.append(
            f"⚠️ CORRECCIÓN APRENDIDA:\n"
            f"Pregunta original: {ec.original_question[:300]}\n"
            f"Respuesta INCORRECTA: {ec.wrong_answer[:200]}...\n"
            f"Respuesta CORRECTA: {ec.correct_answer[:500]}"
        )
    return "\n\n---\n\n".join(blocks)


def mark_correction_applied(db: Session, correction_id: int) -> None:
    """Incrementa el contador de veces que se aplicó una corrección."""
    ec = db.get(ErrorCorrection, correction_id)
    if ec:
        ec.times_applied = (ec.times_applied or 0) + 1


# ── Feedback en mensajes ─────────────────────────────────────────────
def save_feedback(
    db: Session, message_id: int, score: float, text: str | None = None
) -> bool:
    """Guarda feedback en un mensaje específico."""
    msg = db.get(ConversationMessage, message_id)
    if not msg:
        return False
    msg.feedback_score = score
    msg.feedback_text = text
    return True


def get_average_feedback(db: Session, limit: int = 100) -> dict:
    """Calcula métricas de feedback promedio."""
    msgs = (
        db.query(ConversationMessage)
        .filter(
            ConversationMessage.role == "assistant",
            ConversationMessage.feedback_score.isnot(None),
        )
        .order_by(ConversationMessage.id.desc())
        .limit(limit)
        .all()
    )
    if not msgs:
        return {"total_rated": 0, "avg_score": 0.0, "positive_pct": 0.0, "negative_pct": 0.0}

    scores = [m.feedback_score for m in msgs if m.feedback_score is not None]
    total = len(scores)
    avg = sum(scores) / total if total else 0
    positive = sum(1 for s in scores if s > 0)
    negative = sum(1 for s in scores if s < 0)

    return {
        "total_rated": total,
        "avg_score": round(avg, 3),
        "positive_pct": round((positive / total) * 100, 1) if total else 0,
        "negative_pct": round((negative / total) * 100, 1) if total else 0,
    }


# ── Conversaciones multi-turno ───────────────────────────────────────
def get_or_create_conversation(db: Session, conversation_id: str) -> Conversation:
    """Obtiene o crea una conversación."""
    conv = db.get(Conversation, conversation_id)
    if not conv:
        conv = Conversation(id=conversation_id)
        db.add(conv)
        db.flush()
    return conv


def add_message(
    db: Session, conversation_id: str, role: str, content: str
) -> ConversationMessage:
    """Agrega un mensaje a la conversación."""
    msg = ConversationMessage(
        conversation_id=conversation_id,
        role=role,
        content=content,
    )
    db.add(msg)

    # Actualizar conteo
    conv = db.get(Conversation, conversation_id)
    if conv:
        conv.total_messages = (conv.total_messages or 0) + 1
        conv.updated_at = datetime.now(timezone.utc)

    db.flush()
    return msg


def get_conversation_history(
    db: Session, conversation_id: str, last_n: int = 20
) -> list[ConversationMessage]:
    """Obtiene los últimos N mensajes de una conversación."""
    return (
        db.query(ConversationMessage)
        .filter(ConversationMessage.conversation_id == conversation_id)
        .order_by(ConversationMessage.id.desc())
        .limit(last_n)
        .all()
    )[::-1]  # Revertir para orden cronológico


def history_to_context(messages: list[ConversationMessage], max_chars: int = 4000) -> str:
    """Convierte historial de conversación a contexto para el prompt."""
    if not messages:
        return ""
    blocks: list[str] = []
    total = 0
    for msg in messages[-10:]:  # Solo últimos 10
        role = "Usuario" if msg.role == "user" else "SCORPIO"
        line = f"{role}: {msg.content[:500]}"
        if total + len(line) > max_chars:
            break
        blocks.append(line)
        total += len(line)
    return "\n".join(blocks)


def auto_title_conversation(db: Session, conversation_id: str, first_message: str) -> None:
    """Genera un título automático basado en el primer mensaje."""
    conv = db.get(Conversation, conversation_id)
    if conv and conv.title == "Nueva conversación":
        # Tomar primeras palabras significativas
        words = first_message.split()[:8]
        title = " ".join(words)
        if len(title) > 80:
            title = title[:77] + "..."
        conv.title = title


def list_conversations(db: Session, limit: int = 50) -> list[Conversation]:
    """Lista las conversaciones más recientes."""
    return (
        db.query(Conversation)
        .order_by(Conversation.updated_at.desc())
        .limit(limit)
        .all()
    )
