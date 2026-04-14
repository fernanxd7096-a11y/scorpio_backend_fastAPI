"""Endpoints de feedback, correcciones y aprendizaje de errores."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.chat import CorrectionOut, CorrectionRequest, FeedbackRequest
from app.services import error_learning

router = APIRouter()


@router.post("/feedback")
def submit_feedback(body: FeedbackRequest, db: Session = Depends(get_db)) -> dict:
    """Califica una respuesta del asistente. Score: -1 (mala), 0 (neutral), 1 (buena)."""
    ok = error_learning.save_feedback(db, body.message_id, body.score, body.text)
    if not ok:
        raise HTTPException(status_code=404, detail="Mensaje no encontrado")
    db.commit()
    return {"saved": True, "message_id": body.message_id, "score": body.score}


@router.get("/feedback/stats")
def feedback_stats(db: Session = Depends(get_db)) -> dict:
    """Métricas de satisfacción: promedio de feedback, % positivo/negativo."""
    return error_learning.get_average_feedback(db)


@router.post("/corrections", response_model=CorrectionOut)
def submit_correction(body: CorrectionRequest, db: Session = Depends(get_db)) -> CorrectionOut:
    """El usuario corrige una respuesta equivocada. SCORPIO aprende para no repetir el error."""
    ec = error_learning.save_correction(
        db,
        conversation_id=body.conversation_id,
        original_question=body.original_question,
        wrong_answer=body.wrong_answer,
        correct_answer=body.correct_answer,
    )
    db.commit()
    return CorrectionOut(
        id=ec.id,
        original_question=ec.original_question,
        correct_answer=ec.correct_answer,
        times_applied=ec.times_applied,
        created_at=ec.created_at,
    )


@router.get("/corrections", response_model=list[CorrectionOut])
def list_corrections(
    limit: int = 50, db: Session = Depends(get_db)
) -> list[CorrectionOut]:
    """Lista las correcciones guardadas."""
    from app.models.conversation import ErrorCorrection

    rows = (
        db.query(ErrorCorrection)
        .order_by(ErrorCorrection.id.desc())
        .limit(limit)
        .all()
    )
    return [
        CorrectionOut(
            id=ec.id,
            original_question=ec.original_question,
            correct_answer=ec.correct_answer,
            times_applied=ec.times_applied,
            created_at=ec.created_at,
        )
        for ec in rows
    ]
