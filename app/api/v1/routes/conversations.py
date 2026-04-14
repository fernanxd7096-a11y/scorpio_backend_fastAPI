"""Endpoints de conversaciones y diálogo multi-turno."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.chat import ConversationListItem, ConversationOut, MessageOut
from app.services import error_learning

router = APIRouter()


@router.get("/conversations", response_model=list[ConversationListItem])
def list_conversations(
    limit: int = 50, db: Session = Depends(get_db)
) -> list[ConversationListItem]:
    """Lista todas las conversaciones ordenadas por última actividad."""
    convs = error_learning.list_conversations(db, limit=limit)
    return [
        ConversationListItem(
            id=c.id,
            title=c.title,
            updated_at=c.updated_at,
            total_messages=c.total_messages,
        )
        for c in convs
    ]


@router.get("/conversations/{conversation_id}", response_model=ConversationOut)
def get_conversation(
    conversation_id: str, db: Session = Depends(get_db)
) -> ConversationOut:
    """Obtiene una conversación completa con todos sus mensajes."""
    from app.models.conversation import Conversation

    conv = db.get(Conversation, conversation_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversación no encontrada")

    messages = error_learning.get_conversation_history(db, conversation_id, last_n=200)
    return ConversationOut(
        id=conv.id,
        title=conv.title,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
        total_messages=conv.total_messages,
        messages=[
            MessageOut(
                id=m.id,
                role=m.role,
                content=m.content,
                created_at=m.created_at,
                feedback_score=m.feedback_score,
                feedback_text=m.feedback_text,
            )
            for m in messages
        ],
    )


@router.delete("/conversations/{conversation_id}")
def delete_conversation(
    conversation_id: str, db: Session = Depends(get_db)
) -> dict:
    """Elimina una conversación y todos sus mensajes."""
    from app.models.conversation import Conversation, ConversationMessage

    conv = db.get(Conversation, conversation_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversación no encontrada")

    db.query(ConversationMessage).filter(
        ConversationMessage.conversation_id == conversation_id
    ).delete()
    db.delete(conv)
    db.commit()
    return {"deleted": True, "conversation_id": conversation_id}
