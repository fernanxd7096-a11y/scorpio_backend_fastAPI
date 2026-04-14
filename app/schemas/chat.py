from datetime import datetime

from pydantic import BaseModel, Field


# ── Chat básico ──────────────────────────────────────────────────────
class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=8000)
    conversation_id: str | None = None


class RiskSource(BaseModel):
    id: int
    title: str
    category: str
    company: str | None = None


class ChatResponse(BaseModel):
    reply: str
    conversation_id: str
    sources: list[RiskSource] = []
    used_llm: bool = False
    memory_snippets_used: int = 0
    corrections_applied: int = 0
    confidence: float | None = None  # 0-1, autoevaluación de la IA


# ── Diálogo / conversación multi-turno ───────────────────────────────
class MessageOut(BaseModel):
    id: int
    role: str
    content: str
    created_at: datetime
    feedback_score: float | None = None
    feedback_text: str | None = None


class ConversationOut(BaseModel):
    id: str
    title: str
    created_at: datetime
    updated_at: datetime
    total_messages: int
    messages: list[MessageOut] = []


class ConversationListItem(BaseModel):
    id: str
    title: str
    updated_at: datetime
    total_messages: int


# ── Feedback y correcciones ──────────────────────────────────────────
class FeedbackRequest(BaseModel):
    message_id: int
    score: float = Field(ge=-1, le=1, description="-1 mala, 0 neutral, 1 buena")
    text: str | None = None


class CorrectionRequest(BaseModel):
    conversation_id: str
    original_question: str
    wrong_answer: str
    correct_answer: str = Field(min_length=1, max_length=8000)


class CorrectionOut(BaseModel):
    id: int
    original_question: str
    correct_answer: str
    times_applied: int
    created_at: datetime


# ── Análisis de datos subidos ────────────────────────────────────────
class ColumnInfo(BaseModel):
    name: str
    dtype: str
    null_count: int = 0
    unique_count: int = 0
    sample_values: list[str] = []
    min_val: str | None = None
    max_val: str | None = None
    mean_val: str | None = None


class DatasetAnalysis(BaseModel):
    id: int
    filename: str
    file_type: str
    row_count: int
    column_count: int
    columns: list[ColumnInfo] = []
    summary: str = ""
    insights: list[str] = []
    suggested_queries: list[str] = []
    anomalies: list[str] = []


class NaturalQueryRequest(BaseModel):
    dataset_id: int
    question: str = Field(min_length=1, max_length=4000)


class NaturalQueryResponse(BaseModel):
    question: str
    generated_query: str = ""
    result_summary: str = ""
    result_data: list[dict] = []
    explanation: str = ""
