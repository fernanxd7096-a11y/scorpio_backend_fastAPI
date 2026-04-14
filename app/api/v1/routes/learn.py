from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.services import learning_memory

router = APIRouter()


@router.get("/learn/stats")
def learn_stats(db: Session = Depends(get_db)) -> dict[str, int]:
    """Entradas guardadas en memoria de aprendizaje (interacciones previas indexadas)."""
    return {"memory_entries": learning_memory.count_memories(db)}
