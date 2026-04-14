from fastapi import APIRouter, Depends, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload

from app.db.session import get_db
from app.models.risk_pattern import RiskPattern
from app.schemas.chat import RiskSource

router = APIRouter()


@router.get("/risk/patterns", response_model=list[RiskSource])
def list_patterns(
    db: Session = Depends(get_db),
    q: str | None = Query(default=None, max_length=200),
    limit: int = Query(default=20, ge=1, le=100),
) -> list[RiskSource]:
    query = db.query(RiskPattern)
    if q and q.strip():
        term = f"%{q.strip()}%"
        query = query.filter(
            or_(
                RiskPattern.title.ilike(term),
                RiskPattern.summary.ilike(term),
                RiskPattern.keywords.ilike(term),
                RiskPattern.category.ilike(term),
            )
        )
    rows = query.options(joinedload(RiskPattern.company)).order_by(RiskPattern.id.desc()).limit(limit).all()
    out: list[RiskSource] = []
    for p in rows:
        company_name = p.company.name if p.company else None
        out.append(RiskSource(id=p.id, title=p.title, category=p.category, company=company_name))
    return out
