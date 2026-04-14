from __future__ import annotations

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class RiskPattern(Base):
    __tablename__ = "risk_patterns"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    company_id: Mapped[int | None] = mapped_column(ForeignKey("companies.id"), nullable=True, index=True)
    title: Mapped[str] = mapped_column(String(255))
    category: Mapped[str] = mapped_column(String(80), index=True)  # fraude, almacen, continuidad, ciber
    summary: Mapped[str] = mapped_column(Text)
    prevention: Mapped[str] = mapped_column(Text)
    keywords: Mapped[str] = mapped_column(String(500), default="")  # separadas por coma

    company: Mapped["Company | None"] = relationship(back_populates="risk_patterns")
