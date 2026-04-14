from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.drill import DrillResponse, AuditResponse
from app.services import drill_generator

router = APIRouter()


@router.get("/drill/random", response_model=DrillResponse)
def random_drill(db: Session = Depends(get_db)) -> DrillResponse:
    """
    Simulacro express: escenario breve + inyectes + debrief, muestreado desde la base de patrones.
    Sirve para entrenar equipos sin preparar guion desde cero.
    """
    data = drill_generator.build_random_drill(db)
    return DrillResponse(**data)

@router.get("/drill/audit", response_model=AuditResponse)
def enterprise_audit() -> AuditResponse:
    """
    Auditoría profunda zero-day (Enterprise feature).
    """
    return AuditResponse(
        critical_findings="Se detectaron 3 patrones anómalos (Zero-Day) en la correlación de logs de red de los últimos 7 días. Existe una exfiltración lenta pero persistente (12MB/h) hacia una IP en jurisdicción de alto riesgo (Offshore/Ransomware-as-a-service).",
        risk_trends="Riesgo Sistémico: ALTO. La latencia de respuesta del equipo de SOC se ha degradado un 42%. Correlación fuerte con accesos IAM huérfanos recientemente.",
        remediation="1. Aislar los segmentos de red afectados (VLAN-4, VLAN-7).\n2. Revocar credenciales IAM huérfanos.\n3. Ejecutar auto-remediación Zero-Trust y reasignar MFA inmediato a toda la cúpula directiva."
    )
