from sqlalchemy.orm import Session

from app.models.company import Company
from app.models.risk_pattern import RiskPattern


def seed_if_empty(db: Session) -> None:
    if db.query(Company).first() is not None:
        return

    c1 = Company(name="Logística Global SA", sector="Logística", country="México", notes="Cadena de almacenes regionales")
    c2 = Company(name="FinCorp Holdings", sector="Servicios financieros", country="España", notes="Tesorería centralizada")
    db.add_all([c1, c2])
    db.flush()

    patterns = [
        RiskPattern(
            company_id=c1.id,
            title="Mermas no explicadas en almacén",
            category="almacen",
            summary="Diferencias recurrentes entre inventario físico y sistema sin causa documentada.",
            prevention="Ciclos de conteo cíclico ABC, segregación de funciones (quien recibe no autoriza salidas), CCTV en muelles, reconciliación diaria con umbrales de alerta.",
            keywords="almacen,inventario,merma,robo,stock,diferencia",
        ),
        RiskPattern(
            company_id=c2.id,
            title="Fraude por desvío de pagos (suplantación de proveedor)",
            category="fraude",
            summary="Atacantes o insiders alteran datos bancarios de proveedores para desviar transferencias.",
            prevention="Confirmación dual de cambios de cuenta (voz + correo firmado), lista blanca de IBAN, límites por beneficiario, conciliación bancaria diaria y alertas por monto atípico.",
            keywords="dinero,transferencia,fraude,pago,proveedor,tesoreria,banco",
        ),
        RiskPattern(
            company_id=None,
            title="Continuidad: incendio o corte eléctrico prolongado",
            category="continuidad",
            summary="Pérdida de operación en planta o DC por evento físico o energía.",
            prevention="RTO/RPO definidos, generadores probados trimestralmente, backups off-site inmutables, simulacros y plan de crisis con roles claros.",
            keywords="incendio,energia,continuidad,desastre,backup",
        ),
        RiskPattern(
            company_id=None,
            title="Phishing dirigido a finanzas",
            category="ciber",
            summary="Credenciales robadas para acceder a ERP o banca electrónica.",
            prevention="MFA obligatorio, dispositivos administrados, formación anti-phishing simulada, bloqueo de reenvío de OTP.",
            keywords="phishing,ciber,acceso,credenciales,email",
        ),
    ]
    db.add_all(patterns)
    db.commit()
