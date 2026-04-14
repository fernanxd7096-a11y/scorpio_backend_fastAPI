from pydantic import BaseModel, Field


class DrillResponse(BaseModel):
    title: str
    category: str
    pattern_id: int | None = None
    setup: str = Field(description="Contexto narrativo del simulacro")
    injects: list[str] = Field(default_factory=list, description="Giros para el facilitador")
    debrief: list[str] = Field(default_factory=list, description="Preguntas de cierre")
    prevention_reminder: str = ""

class AuditResponse(BaseModel):
    critical_findings: str
    risk_trends: str
    remediation: str
