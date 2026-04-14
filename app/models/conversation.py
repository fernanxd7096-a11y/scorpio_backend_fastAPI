"""Modelo de conversación completo para diálogo multi-turno con historial."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import DateTime, Enum, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Conversation(Base):
    """Hilo de conversación persistente."""

    __tablename__ = "conversations"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    title: Mapped[str] = mapped_column(String(255), default="Nueva conversación")
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )
    total_messages: Mapped[int] = mapped_column(Integer, default=0)

    messages: Mapped[list["ConversationMessage"]] = relationship(
        back_populates="conversation", order_by="ConversationMessage.created_at"
    )


class ConversationMessage(Base):
    """Mensaje individual dentro de una conversación."""

    __tablename__ = "conversation_messages"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    conversation_id: Mapped[str] = mapped_column(
        String(40), ForeignKey("conversations.id"), index=True
    )
    role: Mapped[str] = mapped_column(
        Enum("user", "assistant", "system", name="msg_role"), index=True
    )
    content: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc)
    )
    # Calificación del usuario sobre la respuesta del asistente (-1 mala, 0 neutral, 1 buena)
    feedback_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    feedback_text: Mapped[str | None] = mapped_column(Text, nullable=True)

    conversation: Mapped["Conversation"] = relationship(back_populates="messages")


class ErrorCorrection(Base):
    """Correcciones explícitas: el usuario dice que la IA se equivocó y da la respuesta correcta."""

    __tablename__ = "error_corrections"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    conversation_id: Mapped[str] = mapped_column(String(40), index=True)
    original_question: Mapped[str] = mapped_column(Text)
    wrong_answer: Mapped[str] = mapped_column(Text)
    correct_answer: Mapped[str] = mapped_column(Text)
    keywords: Mapped[str] = mapped_column(String(600), default="")
    times_applied: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc)
    )


class UploadedDataset(Base):
    """Registro de bases de datos/archivos subidos por el usuario para análisis."""

    __tablename__ = "uploaded_datasets"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    filename: Mapped[str] = mapped_column(String(500))
    file_type: Mapped[str] = mapped_column(String(50))  # csv, xlsx, json, sql
    row_count: Mapped[int] = mapped_column(Integer, default=0)
    column_count: Mapped[int] = mapped_column(Integer, default=0)
    columns_json: Mapped[str] = mapped_column(Text, default="{}")  # JSON con info de columnas
    summary: Mapped[str] = mapped_column(Text, default="")  # Resumen generado por IA
    sample_data_json: Mapped[str] = mapped_column(Text, default="[]")  # Primeras filas
    analysis_json: Mapped[str] = mapped_column(Text, default="{}")  # Análisis completo
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc)
    )
