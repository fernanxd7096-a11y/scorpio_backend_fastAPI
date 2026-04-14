"""Genera escenarios cortos de simulacro a partir de patrones de riesgo (mesa de crisis / tabletop)."""

from __future__ import annotations

import random

from sqlalchemy.orm import Session

from app.models.risk_pattern import RiskPattern


def _default_drill() -> dict:
    return {
        "title": "Simulacro: intrusión en tesorería (plantilla)",
        "category": "fraude",
        "pattern_id": None,
        "setup": (
            "08:30. El equipo de tesorería recibe un correo aparentemente del CFO pidiendo "
            "«urgente» una transferencia a una cuenta nueva. Nadie puede localizar al CFO por teléfono."
        ),
        "injects": [
            "Inyecte 1: El banco confirma que la cuenta destino se abrió hace 48 h.",
            "Inyecte 2: RR.HH. avisa que un analista de pagos no ha llegado y su MFA está desactivado.",
            "Inyecte 3: Redes sociales muestran al CFO en reunión externa sin cobertura.",
        ],
        "debrief": [
            "¿Qué regla de doble control se debió activar antes del pago?",
            "¿Quién tiene autoridad para parar la operación y cómo se documenta?",
            "¿Qué se comunica a auditoría y en qué plazo?",
        ],
        "prevention_reminder": (
            "Confirmación fuera de banda de cambios de cuenta; MFA obligatorio; lista blanca de beneficiarios."
        ),
    }


def build_random_drill(db: Session) -> dict:
    rows = db.query(RiskPattern).all()
    if not rows:
        return _default_drill()

    p: RiskPattern = random.choice(rows)
    hour = 8 + random.randint(0, 3)
    minute = random.choice([0, 15, 30, 45])

    setup = (
        f"{hour:02d}:{minute:02d}. Activación de simulacro ligado al patrón «{p.title}» ({p.category}). "
        f"Contexto operativo: {p.summary}"
    )

    injects = _injects_for_category(p.category, p.title)
    debrief = _debrief_for_category(p.category)

    return {
        "title": f"Simulacro express — {p.title}",
        "category": p.category,
        "pattern_id": p.id,
        "setup": setup,
        "injects": injects,
        "debrief": debrief,
        "prevention_reminder": (p.prevention or "")[:520],
    }


def _injects_for_category(category: str, title: str) -> list[str]:
    c = (category or "").lower()
    base = [
        f"Inyecte 1: Aparece evidencia contradictoria sobre «{title[:60]}».",
        "Inyecte 2: Medios o redes publican un rumor que presiona la decisión en 30 minutos.",
        "Inyecte 3: Legal exige una postura formal antes del cierre bancario.",
    ]
    if "fraude" in c or "ciber" in c:
        return [
            "Inyecte 1: Un usuario con privilegios pide desactivar temporalmente MFA «solo hoy».",
            "Inyecte 2: El SOC ve tráfico TLS hacia un dominio recién registrado.",
            "Inyecte 3: Finanzas confirma un cambio de IBAN que nadie autorizó por escrito.",
        ]
    if "almac" in c or "log" in c:
        return [
            "Inyecte 1: El WMS muestra picos de salidas sin orden de transporte asociada.",
            "Inyecte 2: Un turno nocturno reporta cámaras «en mantenimiento» en muelle 3.",
            "Inyecte 3: Inventario cíclico detecta discrepancia justo antes de auditoría externa.",
        ]
    if "continu" in c:
        return [
            "Inyecte 1: Corte de energía extendido; generador no arranca a la primera.",
            "Inyecte 2: Proveedor crítico declara fuerza mayor simultánea.",
            "Inyecte 3: Equipo remoto pierde VPN corporativa durante 20 minutos.",
        ]
    return base


def _debrief_for_category(category: str) -> list[str]:
    c = (category or "").lower()
    common = [
        "¿Qué señal temprana se ignoró y por qué?",
        "¿Qué decisión tomarían en los próximos 15 minutos con la información disponible?",
    ]
    if "fraude" in c or "ciber" in c:
        return common + [
            "¿Qué canal usarían para validar identidad y mandato (voz, presencial, herramienta interna)?",
        ]
    if "almac" in c:
        return common + [
            "¿Qué segregación de funciones falta entre recepción, despacho y ajuste de stock?",
        ]
    if "continu" in c:
        return common + [
            "¿Cuál es su RTO/RPO real para este proceso y quién lo certifica?",
        ]
    return common + ["Cierre: registrar acta de simulacro, responsables y lecciones aprendidas."]
