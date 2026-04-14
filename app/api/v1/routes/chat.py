"""Chat endpoint mejorado con diálogo multi-turno y aprendizaje de errores."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.chat import ChatRequest, ChatResponse
from app.services import error_learning, learning_memory, risk_assistant

router = APIRouter()


@router.post("/chat", response_model=ChatResponse)
async def chat(body: ChatRequest, db: Session = Depends(get_db)) -> ChatResponse:
    conv_id = risk_assistant.new_conversation_id(body.conversation_id)

    # 1. Obtener/crear conversación
    error_learning.get_or_create_conversation(db, conv_id)

    # 2. Guardar mensaje del usuario
    error_learning.add_message(db, conv_id, "user", body.message)

    # 3. Auto-título en primer mensaje
    error_learning.auto_title_conversation(db, conv_id, body.message)

    # 4. Buscar patrones de riesgo
    patterns = risk_assistant.search_patterns(db, body.message)
    pattern_ctx = risk_assistant.patterns_to_context(patterns, db)

    # 5. Buscar memoria de interacciones previas
    memory_ctx, n_mem = learning_memory.recall_for_context(db, body.message, conv_id, limit=5)

    # 6. Buscar correcciones previas (aprender de errores)
    corrections = error_learning.find_relevant_corrections(db, body.message, limit=3)
    corrections_ctx = error_learning.corrections_to_context(corrections)
    n_corrections = len(corrections)

    # 7. Obtener historial de conversación
    history = error_learning.get_conversation_history(db, conv_id, last_n=10)
    history_ctx = error_learning.history_to_context(history)

    # 8. Construir contexto completo
    context_parts = [pattern_ctx]
    if memory_ctx:
        context_parts.append(
            f"=== Memoria aprendida (interacciones previas) ===\n{memory_ctx}"
        )
    context = "\n\n".join(p for p in context_parts if p.strip())

    # 9. Generar respuesta
    sources = risk_assistant.patterns_to_sources(patterns, db)
    reply, used_llm, confidence = await risk_assistant.generate_reply(
        body.message,
        context,
        conversation_history=history_ctx,
        corrections_context=corrections_ctx,
    )

    # 10. Marcar correcciones como aplicadas
    for ec in corrections:
        error_learning.mark_correction_applied(db, ec.id)

    # 11. Guardar respuesta del asistente
    error_learning.add_message(db, conv_id, "assistant", reply)

    # 12. Persistir en memoria de aprendizaje
    try:
        learning_memory.persist_interaction(db, conv_id, body.message, reply)
        db.commit()
    except Exception:
        db.rollback()

    return ChatResponse(
        reply=reply,
        conversation_id=conv_id,
        sources=sources,
        used_llm=used_llm,
        memory_snippets_used=n_mem,
        corrections_applied=n_corrections,
        confidence=confidence,
    )
